from math import sqrt
import cv2
import os
import numpy as np
from openpiv import pyprocess, validation, filters, scaling, preprocess, tools
from .logger import log
import time
from PySide6.QtCore import QObject, Signal, QThread

LINE_BAND = 16.0


class PIVWorker(QObject):
    frame_ready = Signal(np.ndarray)
    finished = Signal()
    progress = Signal(dict)

    def __init__(self, video_path, settings_obj):
        super().__init__()
        self.video_path = video_path
        self.settings_obj = settings_obj
        self.running = True
        self._paused = False
        self.current_roi = None
        self.roi_mask = None
        self.calibration = None
        self._last_calib_key = None
        self.gsd = None

        self.desired_width = 1200
        self.desired_height = 675
        
        self.roi_mode: str | None = None 
        self.line_info: dict | None = None
        self.min_roi_size = 0.0 
        self.prev_analysis_frame = None 

    def _calib_key(self):
        if not self.calibration:
            return None
        return (
            self.calibration.get("height_m"),
            self.calibration.get("sensor_width_mm"),
            self.calibration.get("focal_length_mm"),
        )

    def set_calibration(self, calibration:dict | None):
        self.calibration = calibration

    def set_roi(self, roi: dict):
        if roi is None:
            self.current_roi = None
            self.roi_mask = None
            self.line_info = None
            self.roi_mode = None
            self.prev_analysis_frame = None
            return
        
        roi_type = roi.get("type")
        frame_w = roi.get("frame_width")
        frame_h = roi.get("frame_height")

        if frame_w and frame_h:
            sx = self.desired_width / frame_w
            sy = self.desired_height / frame_h
        else:
            sx = sy = 1.0

        if roi_type == "rect":
            x_src = float(roi.get("x", 0.0))
            y_src = float(roi.get("y", 0.0))
            w_src = float(roi.get("width", 0.0))
            h_src = float(roi.get("height", 0.0))

            rx = int(round(x_src * sx))
            ry = int(round(y_src * sy))
            rw = int(round(w_src * sx))
            rh = int(round(h_src * sy))

            rx = max(0, min(rx, self.desired_width - 1))
            ry = max(0, min(ry, self.desired_height - 1))
            rw = max(0, min(rw, self.desired_width - rx))
            rh = max(0, min(rh, self.desired_height - ry))

            if rw < self.min_roi_size or rh < self.min_roi_size:
                print(
                    f"PIVWorker: rect ROI too small in analysis space "
                    f"({rw}×{rh}px), keeping previous ROI"
                )
                return

            self.current_roi = dict(roi)
            self.roi_mask = {"x": rx, "y": ry, "w": rw, "h": rh}
            self.line_info = None
            self.roi_mode = "rect"
            self.prev_analysis_frame = None

        elif roi_type == "line":
            x1_src = float(roi.get("x1", 0.0))
            y1_src = float(roi.get("y1", 0.0))
            x2_src = float(roi.get("x2", 0.0))
            y2_src = float(roi.get("y2", 0.0))

            x1_a = x1_src * sx
            y1_a = y1_src * sy
            x2_a = x2_src * sx
            y2_a = y2_src * sy

            x_min = min(x1_a, x2_a)
            y_min = min(y1_a, y2_a)
            x_max = max(x1_a, x2_a)
            y_max = max(y1_a, y2_a)

            margin = max(LINE_BAND, 10.0) 
            x_min -= margin
            y_min -= margin
            x_max += margin
            y_max += margin

            x_min = max(0.0, x_min)
            y_min = max(0.0, y_min)
            x_max = min(self.desired_width - 1.0, x_max)
            y_max = min(self.desired_height - 1.0, y_max)

            rx = int(round(x_min))
            ry = int(round(y_min))
            rw = int(round(x_max - x_min))
            rh = int(round(y_max - y_min))

            min_side = float(self.min_roi_size or 0.0)
            if rw < min_side or rh < min_side:
                print(
                    f"PIVWorker: line ROI bounding box {rw}×{rh}px too small "
                    f"(min {min_side:.1f}px), ignoring"
                )
                self.current_roi = None
                self.roi_mask = None
                self.line_info = None
                self.roi_mode = None
                self.prev_analysis_frame = None
                return

            self.current_roi = dict(roi)
            self.roi_mask = {"x": rx, "y": ry, "w": rw, "h": rh}

            x1_c = x1_a - x_min
            y1_c = y1_a - y_min
            x2_c = x2_a - x_min
            y2_c = y2_a - y_min

            self.line_info = {
                "x1": x1_c,
                "y1": y1_c,
                "x2": x2_c,
                "y2": y2_c,
                "band": LINE_BAND # the "thickness" of the line to do the calculations
            }

            self.roi_mode = "line"
            self.prev_analysis_frame = None
        
        else:
            print("PIVWorker: unknown ROI type, ignoring", roi)
            return

    def stop(self):
        self.running = False
        self._paused = False 
    
    def set_paused(self, paused: bool):
        self._paused = paused

    def run(self):
        # Video capture using OpenCV

        self.running = True
        self._paused = False

        cap = self.open_video()
        
        if not cap:
            self.finished.emit()
            return
        
        fps = cap.get(cv2.CAP_PROP_FPS) or 0.0
        print("[PIV] fps:", fps)
        settings = self.get_settings()
        performance = self.process_video(cap, settings)

        # cleanup and log
        cap.release()
        try:
            log(settings, performance)
        except Exception as e:
            print(f"Logging failed: {e}")
        self.finished.emit()

    def open_video(self):
            cap = cv2.VideoCapture(self.video_path)
            if not cap.isOpened():
                print("Cannot open video")
                return None
            return cap

    def get_settings(self):
        config = self.settings_obj.get_config()
        min_side = max(config["winsize"], config["searchsize"])
        min_roi_size = max(float(min_side), 32.0)
        self.min_roi_size = min_roi_size

        settings = {
            "video": os.path.basename(self.video_path).split('/')[-1],
            "desired_width": self.desired_width,
            "desired_height": self.desired_height,
            "winsize": config["winsize"],
            "searchsize": config["searchsize"],
            "overlap": config["overlap"],
            "dt": config["dt"],
            "threshold": config["threshold"],
            "max_iter": config["max_iter"],
            "kernel_size": config["kernel_size"], 
            "step": config["step"],
            "min_roi_size": self.min_roi_size,
        }

        return settings
    
    def process_video(self, cap, settings):
        total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        fps = cap.get(cv2.CAP_PROP_FPS)
        prev_analysis_frame = None
        start_time = time.time()
        frame_counter = 0
        run_time = 0.0
        mean_time = 0.0
        M2 = 0.0
        variance = 0.0
        std_dev = 0.0
        eta_uncertainty = 0.0
        last_frame_time = time.time()
        remaining_time_sec = 0.0

        mean_speed = None
        max_speed = None

        while self.running and cap.isOpened():
            if self._paused:
                QThread.msleep(20)
                continue
            settings = self.get_settings()

            cal_key = self._calib_key()
            if cal_key != self._last_calib_key:
                self.gsd = self.compute_gsd(settings)
                self._last_calib_key = cal_key

            ret, color_frame = cap.read()
            if not ret:
                break

            line_profile_s = None
            line_profile_v = None
            mean_speed = None
            max_speed = None
            
            color_frame = cv2.resize(color_frame, (settings["desired_width"], settings["desired_height"]))

            # Make copy of frame & convert it in grayscale for OpenPIV analysis
            gray = cv2.cvtColor(color_frame, cv2.COLOR_BGR2GRAY)
            analysis_frame = preprocess.contrast_stretch(gray)

            # Apply ROI for analysis
            if self.roi_mask is not None:
                rx = self.roi_mask["x"]
                ry = self.roi_mask["y"]
                rw = self.roi_mask["w"]
                rh = self.roi_mask["h"]

                min_side = settings["winsize"]
                if rw < min_side or rh < min_side:
                    prev_analysis_frame = None
                    print(
                        f"PIVWorker: ROI {rw}×{rh}px too small for PIV window, "
                        f"skipping frame but keeping ROI"
                    )
                    self.frame_ready.emit(color_frame)
                    continue

                analysis_frame_roi = analysis_frame[ry:ry+rh, rx:rx+rw]

            else:
                analysis_frame_roi = analysis_frame
                rx = ry = 0

            # if (analysis_frame_roi.shape[0] < settings["winsize"] or
            #     analysis_frame_roi.shape[1] < settings["winsize"]):
            #     prev_analysis_frame = None

            #     print("ROI too small for PIV window") #Maybe send a warning
            #     self.frame_ready.emit(color_frame)
            #     continue

            run_time = time.time() - start_time

            
            if prev_analysis_frame is not None:
                if prev_analysis_frame.shape != analysis_frame_roi.shape:
                    prev_analysis_frame = None
                else:
                    u, v, sig2noise = pyprocess.extended_search_area_piv(
                    prev_analysis_frame, analysis_frame_roi,
                    window_size=settings["winsize"],
                    overlap=settings["overlap"],
                    dt=settings["dt"],
                    search_area_size=settings["searchsize"],
                    sig2noise_method='peak2peak'
                    )
                
                    x, y = pyprocess.get_coordinates(prev_analysis_frame.shape, settings["searchsize"], settings["overlap"])

                    mask_invalid = validation.sig2noise_val(
                        sig2noise,
                        settings["threshold"],
                    )
                    if np.any(mask_invalid):
                        u, v = filters.replace_outliers(
                            u, v,
                            mask_invalid,
                            method='localmean',
                            max_iter=settings["max_iter"],
                            kernel_size=settings["kernel_size"],
                        )

                    #--- Speed calculations ---
                    disp_pixels = np.sqrt(u**2 + v**2)

                    if self.gsd is not None:
                        speed_m_s = (disp_pixels * self.gsd) / settings["dt"]
                        vel_x_phys = (u * self.gsd) / settings["dt"]
                        vel_y_phys = (v * self.gsd) / settings["dt"]
                    else:
                        speed_m_s = disp_pixels / settings["dt"]
                        vel_x_phys = u / settings["dt"]
                        vel_y_phys = v / settings["dt"]

                    valid_mask = (
                        (~mask_invalid) &
                        ~np.isnan(u) &
                        ~np.isnan(v)
                    )

                    valid_speeds = speed_m_s[valid_mask]
                    mean_speed = None
                    max_speed = None
                    line_profile_s = None
                    line_profile_v = None
                    line_draw_mask = None 
                                        
                    if self.roi_mode == "line" and self.line_info is not None:
                        x1 = self.line_info["x1"]
                        y1 = self.line_info["y1"]
                        x2 = self.line_info["x2"]
                        y2 = self.line_info["y2"]
                        band = float(self.line_info.get("band", 10.0))

                        dx = x2 - x1
                        dy = y2 - y1
                        L = np.hypot(dx, dy)

                        if L > 1e-6:
                            tx, ty = dx / L, dy / L # tangent
                            nx, ny = -ty, tx # normal

                            Xc = x
                            Yc = y

                            dist = (Xc - x1) * nx + (Yc - y1) * ny
                            on_line = np.abs(dist) <= band

                            valid_line = on_line & valid_mask
                            line_draw_mask = valid_line 

                            if np.any(valid_line):
                                s = (Xc - x1) * tx + (Yc - y1) * ty
                                v_along = vel_x_phys * tx + vel_y_phys * ty

                                s_line = s[valid_line]
                                v_line = v_along[valid_line]

                                speeds_line = np.abs(v_line)

                                mean_speed = float(speeds_line.mean())
                                max_speed = float(speeds_line.max())

                                if self.gsd is not None:
                                    s_line = s_line * self.gsd

                                line_profile_s = s_line.tolist()
                                line_profile_v = v_line.tolist()
                    else:
                        if valid_speeds.size > 0:
                            mean_speed = float(valid_speeds.mean())
                            max_speed = float(valid_speeds.max())
                        else:
                            mean_speed = None
                            max_speed = None

                    # Overlay vectors
                    rows, cols = u.shape
                    for i in range(0, rows, settings["step"]):
                        for j in range(0, cols, settings["step"]):
                            if mask_invalid[i, j] or np.isnan(u[i, j]) or np.isnan(v[i, j]):
                                continue

                            if line_draw_mask is not None and not line_draw_mask[i, j]:
                                continue

                            pt1 = (int(x[i, j]) + rx, int(y[i, j]) + ry)
                            pt2 = (int(pt1[0] + u[i, j]), int(pt1[1] + v[i, j]))

                            color = (0, 255, 0)

                            cv2.arrowedLine(color_frame, pt1, pt2, color, thickness=1, line_type=cv2.LINE_AA, tipLength=0.4)

                    frame_counter += 1

                    now = time.time()
                    frame_time = now - last_frame_time
                    last_frame_time = now

                    delta = frame_time - mean_time
                    mean_time += delta / frame_counter
                    delta2 = frame_time - mean_time
                    M2 += delta * delta2

                    if frame_counter > 1:
                        variance = M2 / (frame_counter - 1)
                        std_dev = sqrt(variance)

                    remaining_frames = total_frames - frame_counter
                    remaining_time_sec = remaining_frames * mean_time

                    eta_uncertainty = std_dev * sqrt(remaining_frames)

                    # print(f"Processed {frame_counter}/{total_frames} frames, remaining ~{remaining_time_sec:.1f} sec")
                    # print(f"Remaining video time ~{remaining_video_time:.1f} sec")
            prev_analysis_frame = analysis_frame_roi.copy()
            units = "m/s" if self.gsd is not None else "px/s"

            self.progress.emit({
                "processed_frames": frame_counter,
                "total_frames": total_frames,
                "avg_time_per_frame": mean_time,
                "remaining_analysis_time": remaining_time_sec,
                "eta_uncertainty": eta_uncertainty,
                "run_time": run_time,
                "mean_velocity": mean_speed,
                "max_velocity": max_speed,
                "velocity_units": units,
                "roi_type": self.roi_mode,
                "line_profile_s": line_profile_s,
                "line_profile_v": line_profile_v,
                "min_roi_size": self.min_roi_size,
            })

            self.frame_ready.emit(color_frame)

        run_time = time.time() - start_time

        print(
            f"[PIV] finished. processed frames={frame_counter}, "
            f"run_time={run_time:.2f}s"
        )

        performance = {
            "frames": frame_counter,
            "run_time": run_time,
            "processed_frames": frame_counter,
            "total_frames": total_frames,
            "gsd": self.gsd,
            "fps": fps,
            "mean_speed": mean_speed,
            "max_speed": max_speed,
        }
        return performance

    def compute_gsd(self, settings):
        if not self.calibration:
            print("Calibration not set, using pixels/sec")
            return None
        
        print("[PIV] calibration dict:", self.calibration)
        try:
            H = float(self.calibration["height_m"])
            S = float(self.calibration["sensor_width_mm"])
            f = float(self.calibration["focal_length_mm"])
        except (KeyError, ValueError) as e:
            print("Calibration not applied:", e)
            return None

        I = float(settings["desired_width"])
        gsd = (H * S) / (f * I)
        print(f"[PIV] GSD computed: H={H}, S={S}, f={f}, I={I} → gsd={gsd} m/px")
        return gsd
            