import cv2
import numpy as np
from PySide6.QtCore import Qt, QUrl, Slot, QSize, Signal
from PySide6.QtWidgets import QWidget, QToolButton, QHBoxLayout, QVBoxLayout, QSlider, QLabel, QSizePolicy, QStackedLayout
from PySide6.QtGui import QIcon, QImage
from PySide6.QtMultimedia import QMediaPlayer

from .roiVideo import RoiVideo  
from .roiOverlay import RoiOverlay
class VideoPlayer(QWidget):
    video_loaded = Signal(str)
    roi_selected = Signal(dict)
    roi_shape_changed = Signal(str)
    roi_invalid = Signal(str)     
    stop_requested = Signal()
    analysis_started = Signal()
    analysis_paused = Signal()

    def __init__(self, source_path: str | None = None, parent=None):
        super().__init__(parent)
        
        self.setObjectName("VideoPlayer") 
        self.setAttribute(Qt.WA_StyledBackground, True)

        self.player = QMediaPlayer(self)

        self._analysis_info = None
        self._use_analysis_timeline = False
        self._analysis_total_ms = None

        self._has_source = False
        self._analysis_allowed = False
        self._analysis_finished = False 

        self.video_area = QWidget(self)
        self.video_area.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self._area_layout = QStackedLayout(self.video_area)

        self.video = RoiVideo(self.video_area)
        self.video.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.video.roi_invalid.connect(self._on_roi_invalid)

        self._area_layout.addWidget(self.video)

        self.overlay = RoiOverlay(self.video_area)
        self.overlay.hide()
        self.overlay.move(20, 20)

        self.overlay.rect_radio.toggled.connect(self._overlay_shape_changed)
        self.overlay.line_radio.toggled.connect(self._overlay_shape_changed)

        self._roi_shape = "rect"

        self._ico_play = QIcon(":/icons/play.svg")
        self._ico_pause = QIcon(":/icons/pause.svg")
        self._ico_stop = QIcon(":/icons/stop.svg")

        self.play_btn = QToolButton(self)
        self.play_btn.setToolTip("")
        self.play_btn.setAutoRaise(True)
        self.play_btn.setIconSize(QSize(18, 18))

        self.stop_btn = QToolButton(self)
        self.stop_btn.setToolTip("Stop analysis and reset")
        self.stop_btn.setAutoRaise(True)
        self.stop_btn.setIcon(self._ico_stop)
        self.stop_btn.setIconSize(QSize(18,18))
        self.stop_btn.setEnabled(False)
        self.stop_btn.setCursor(Qt.ArrowCursor)

        btn_group = QHBoxLayout()
        btn_group.setContentsMargins(0, 0, 0, 0)
        btn_group.setSpacing(0)

        btn_group.addWidget(self.play_btn)
        btn_group.addWidget(self.stop_btn)

        self.pos_slider = QSlider(Qt.Horizontal)
        self.pos_slider.setRange(0, 0)

        self.time_label = QLabel(self)
        self.time_label.setObjectName("EtaLabel")
        self.time_label.setTextFormat(Qt.RichText)
        self.time_label.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        self.time_label.setMinimumWidth(110)
        # initial text
        self.time_label.setText(self._format_eta_label(0.0, 0.0))

        controls = QHBoxLayout()
        controls.setContentsMargins(6, 6, 10, 6)
        controls.setSpacing(8)

        controls.addLayout(btn_group)
        controls.addWidget(self.pos_slider)
        controls.addWidget(self.time_label)

        root = QVBoxLayout(self)
        root.setContentsMargins(6, 6, 6, 6)
        root.setSpacing(0)
        root.addWidget(self.video_area) 
        root.addLayout(controls)

        self.play_btn.clicked.connect(self.play_pause)
        self.stop_btn.clicked.connect(lambda: self.stop_requested.emit())

        self.player.positionChanged.connect(self._on_position_changed)
        self.player.durationChanged.connect(self._on_duration_changed)
        self.player.playbackStateChanged.connect(self._on_state_changed)
        self.player.errorOccurred.connect(self._on_error)
        self.pos_slider.sliderMoved.connect(self.player.setPosition)

        self._update_state_icons()

        self.piv_controller = None

        self.play_btn.setEnabled(False)
        self.play_btn.setCursor(Qt.ArrowCursor) 

        self.video.roi_committed.connect(self._on_roi_committed)

        if source_path:
            self.set_source(source_path)

    def clear_roi_ui(self):
        self.set_roi_mode(None)

        if hasattr(self.video, "clear_roi"):
            self.video.clear_roi()
        if hasattr(self.video, "set_roi_mode"):
            self.video.set_roi_mode(None)

    def set_source(self, path: str):
        self._use_analysis_timeline = False
        self._analysis_info = None
        self._analysis_total_ms = None
        self.pos_slider.setEnabled(True)

        self.player.stop()
        self.player.setSource(QUrl.fromLocalFile(path))
        self.player.setPosition(0)

        self._has_source = True

        self._update_time_label()
        self.video.clear_frame()

        self.play_btn.setEnabled(True)
        self.play_btn.setCursor(Qt.PointingHandCursor)
        self.play_btn.setToolTip("Start analysis")

        self._show_first_frame(path)

    def _format_eta_label(self, remaining_sec: float | None, unc_sec: float | None) -> str:
        """Build a two-line rich-text label"""

        title_html = '<span style="color:#CF5127; font-weight:600;">Estimated time left</span>'

        if remaining_sec is None:
            time_html = "<span>–</span>"
        else:
            base = self.sec_to_hms(remaining_sec)
            if unc_sec is not None:
                unc = self.sec_to_hms(unc_sec)
                time_html = f"<span>{base} ± {unc}</span>"
            else:
                time_html = f"<span>{base}</span>"

        return f"""{title_html}<div style="text-align:center; width:100%;">{time_html}</div>""".strip()
    
    def _on_roi_invalid(self, msg: str):
        self.roi_invalid.emit(msg)

    def _display_frame(self, frame: np.ndarray, advance_time: bool):
        self._update_time_label()

        rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        h, w, ch = rgb_frame.shape
        bytes_per_line = ch * w
        qimg = QImage(rgb_frame.data, w, h, bytes_per_line, QImage.Format_RGB888)

        self.video.set_frame(qimg)
    
    def update_frame(self, frame: np.ndarray):
        self._display_frame(frame, advance_time=True)

    def _show_first_frame(self, path: str):
        cap = cv2.VideoCapture(path)
        if not cap.isOpened():
            return
        ret, frame = cap.read()
        cap.release()
        if ret:
            self._display_frame(frame, advance_time=False)

    def sec_to_hms(self, seconds: float) -> str:
        total_seconds = int(round(seconds))
        hours = total_seconds // 3600
        minutes = (total_seconds % 3600) // 60
        seconds = total_seconds % 60

        time_parts = []
        if hours > 0:
            time_parts.append(f"{hours}h")
        if minutes > 0:
            time_parts.append(f"{minutes}m")
        if seconds > 0  or not time_parts:
            time_parts.append(f"{seconds}s")

        return " ".join(time_parts)
    
    def set_min_roi_size(self, min_pixels: float | None = None):
        self.video.set_min_sizes(min_pixels)

    # ---------- Controls ----------
    @Slot()
    def play_pause(self):
        playing = self.player.playbackState() == QMediaPlayer.PlaybackState.PlayingState

        if playing:
            # -> pause
            self.player.pause()
            if self.piv_controller is not None:
                self.piv_controller.set_paused(True)
                self.analysis_paused.emit()
        else:
            # -> play (first time or after pause)
            if self._analysis_finished:
                self.reset_after_stop()
                self._analysis_finished = False
            
            self.player.play()
            if self.piv_controller is not None:
                self.piv_controller.start()
            
            self.stop_btn.setEnabled(True)
            self.stop_btn.setCursor(Qt.PointingHandCursor)
            self.analysis_started.emit()

    @Slot(int)
    def _on_position_changed(self, pos_ms: int):
        if self._use_analysis_timeline:
            return 
        if not self.pos_slider.isSliderDown():
            self.pos_slider.setValue(pos_ms)
        self._update_time_label()

    @Slot(int)
    def _on_duration_changed(self, dur_ms: int):
        if self._use_analysis_timeline:
            return 
        self.pos_slider.setRange(0, dur_ms)
        self._update_time_label()

    @Slot()
    def _on_state_changed(self):
        self._update_state_icons()

    @Slot()
    def _on_error(self):
        self.time_label.setText(f"Error: {self.player.errorString()}")

    @Slot()
    def on_piv_finished(self):
        if self._use_analysis_timeline:
        # Remaining time is zero because analysis is done
            self.time_label.setText(self._format_eta_label(0.0, 0.0))
            self.pos_slider.setEnabled(False)
    
        self.player.pause()
        self._update_state_icons()
        self._analysis_finished = True

        if self._analysis_allowed and self._has_source:
            self.play_btn.setEnabled(True)
            self.play_btn.setCursor(Qt.PointingHandCursor)
            self.play_btn.setToolTip("Run analysis again")

        else:
            self.play_btn.setEnabled(False)
            self.play_btn.setCursor(Qt.ArrowCursor)
            self.play_btn.setToolTip("")

        self.stop_btn.setEnabled(False)
        self.stop_btn.setCursor(Qt.ArrowCursor)

    @Slot(dict)
    def on_analysis_progress(self, info):
        self._analysis_info = info
        self._use_analysis_timeline = True

        total_frames = int(info.get("total_frames", 0))
        processed = int(info.get("processed_frames", 0))

        remaining_sec = float(self._analysis_info.get("remaining_analysis_time", 0.0))
        eta_unc_sec = float(self._analysis_info.get("eta_uncertainty", 0.0))

        if self.pos_slider.maximum() != total_frames:
            self.pos_slider.setRange(0, total_frames)
            self.pos_slider.setEnabled(False)
        self.pos_slider.setValue(min(processed, total_frames))

        self.time_label.setText(self._format_eta_label(remaining_sec, eta_unc_sec))
        if total_frames and processed >= total_frames:
            self.on_piv_finished()
    
    @Slot(dict)
    def _on_roi_committed(self, roi: dict):
        """ roi: dict in video pixel coordinates from RoiVideo"""
        self.roi_selected.emit(roi)

    def _overlay_shape_changed(self, checked: bool):
        if not checked:
            return
        shape = "rect" if self.overlay.rect_radio.isChecked() else "line"
        self._roi_shape = shape

        if self._roi_active:
            self.video.set_roi_mode(shape)

        self.roi_shape_changed.emit(shape)

    def set_roi_mode(self, mode: str | None):
        """Enable/disable ROI drawing, mode: "line", "rect", or None"""
        self._roi_active = mode is not None

        if mode is not None:
            shape = mode or self._roi_shape
            self._roi_shape = shape

            self.overlay.rect_radio.setChecked(shape == "rect")
            self.overlay.line_radio.setChecked(shape == "line")

            self.video.set_roi_mode(shape)
            self.overlay.show()
            self.overlay.raise_()
        else:
            self.video.set_roi_mode(None)
            self.overlay.hide()

    def _fmt_ms(self, ms: int) -> str:
        if ms < 0: ms = 0
        total_seconds, ms_rem = divmod(ms, 1000)
        cs = ms_rem // 10
        m, s = divmod(total_seconds, 60)
        h, m = divmod(m, 60)
        return f"{m:02d}:{s:02d}:{cs:02d}"
    
    def _update_time_label(self):
        if self._use_analysis_timeline and self._analysis_info:
            remaining_sec = float(self._analysis_info.get("remaining_analysis_time", 0.0))
            eta_unc_sec = float(self._analysis_info.get("eta_uncertainty", 0.0))
            
            self.time_label.setText(self._format_eta_label(remaining_sec, eta_unc_sec))
            return
        
        cur_sec = int(self.player.position() / 1000.0)
        dur_sec = int(self.player.duration() / 1000.0)
        remaining_sec = max(0, dur_sec - cur_sec)
        self.time_label.setText(self._format_eta_label(float(remaining_sec), 0.0))

    def _update_state_icons(self):
        playing = self.player.playbackState() == QMediaPlayer.PlaybackState.PlayingState
        
        if playing:
            self.play_btn.setIcon(self._ico_pause)
            self.play_btn.setToolTip("Pause analysis")
        else:
            self.play_btn.setIcon(self._ico_play)
            if self.play_btn.isEnabled():
                self.play_btn.setToolTip("Start analysis")
                self.play_btn.setCursor(Qt.PointingHandCursor)
            else:
                self.play_btn.setCursor(Qt.ArrowCursor)
                self.play_btn.setToolTip("")

    def attach_piv_controller(self, controller):
        self.piv_controller = controller
        controller.finished.connect(self.on_piv_finished)
        controller.frame_ready.connect(self.update_frame)

    def set_analysis_allowed(self, allowed: bool):
        self._analysis_allowed = allowed

        if self._has_source:
            self.play_btn.setEnabled(True)
            self.play_btn.setCursor(Qt.PointingHandCursor)
            self.play_btn.setToolTip("Start analysis")

    def reset_after_stop(self):
        self.clear_roi_ui() 
        self._use_analysis_timeline = False
        self._analysis_info = None
        self._analysis_total_ms = None
        self._analysis_finished = False

        self.player.pause()
        self.player.setPosition(0)
        self.pos_slider.setEnabled(True)
        self.pos_slider.setRange(0, int(self.player.duration()))
        self.pos_slider.setValue(0)
        self._update_time_label()

        self.play_btn.setEnabled(self._analysis_allowed and self._has_source)
        self._update_state_icons()

        self.stop_btn.setEnabled(False)
        self.stop_btn.setCursor(Qt.ArrowCursor)