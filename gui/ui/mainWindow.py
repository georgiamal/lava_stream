from PySide6.QtCore import Qt, Slot, QSize
from PySide6.QtWidgets import (
    QMainWindow, QStatusBar, QWidget, QHBoxLayout, QVBoxLayout, 
    QStatusBar, QFrame, QSizePolicy, QLabel, QToolButton, 
    QFileDialog, QDialog, QMessageBox
)
from PySide6.QtGui import QIcon

from ..settings.store import SettingsStore
from analysis.pivController import PIVController
from .menuBar import MenuBar
from .cornerGrip import CornerGrip
from .titleBar import TitleBar
from .videoPlayer import VideoPlayer
from .settingsDialog import SettingsDialog
from ..settings.pivConfigLoader import load_validate
from ..settings.default_piv_config import DEFAULT_PIV_CONFIG
from analysis.pivConfig import PivConfig

DISPLAY_SAMPLES = 5
SMOOTH_WINDOW = 40
LINE_SMOOTH_WINDOW = 60
LINE_DISPLAY_ALPHA = 0.2
LINE_FRAME_SKIP = 3

class MainWindow(QMainWindow):

    def __init__(self):
        super().__init__()

        self._roi_shape = "rect"
        self._status_baseline = "No video loaded"
        self._status_roi_active = False
        self._ico_grip = QIcon(":/icons/grip-diagonal.svg")
        self._roi_min_set = False
        self._summary_enabled_prev = None

        # --- smoothing state for velocity display ---
        self._mean_history = []
        self._max_history = []

        # --- smoothing state for line speeds ---
        self._line_s_ref = None
        self._line_history = []

        # --- smoothing control for line speeds ---
        self._line_display_values = None
        self._line_frame_count = 0

        # --- config file data ---
        self._config_values: dict | None = None

        self.piv_controller = None

        # --- Setup the store for analysis settings
        self.settings_store = SettingsStore()
        self.settings_store.load()
        self._settings_values = self.settings_store.get_preset("Last used") or {}

        # Init default PIV analysis settings
        self.piv_config = PivConfig()
        self.piv_config.set_config(DEFAULT_PIV_CONFIG)
        self.curr_piv_config_name = "default"
        self.curr_piv_config = DEFAULT_PIV_CONFIG.copy()

        self.setWindowFlag(Qt.FramelessWindowHint, True)
        self.setAttribute(Qt.WA_StyledBackground, True)

        outer = QWidget(self, objectName="OuterFrame")
        outer.setAttribute(Qt.WA_StyledBackground, True)

        outer_layout = QVBoxLayout(outer)
        outer_layout.setContentsMargins(1, 1, 1, 1)
        outer_layout.setSpacing(0)

        app_frame = QWidget(objectName="AppFrame")
        app_frame.setAttribute(Qt.WA_StyledBackground, True)

        app_layout = QVBoxLayout(app_frame)
        app_layout.setContentsMargins(0, 0, 0, 0)
        app_layout.setSpacing(0)

        app_layout.addWidget(TitleBar(self))

        # Add menu bar to the screen
        self.menu_bar = MenuBar(self)
        app_layout.addWidget(self.menu_bar)

        self.menu_bar.video_act.triggered.connect(self.choose_video)
        self.menu_bar.analyse_act.triggered.connect(self.open_settings_dialog)
        self.menu_bar.config_act.triggered.connect(self.choose_config_file)
        self.menu_bar.reset_btn.triggered.connect(self.reset_to_defaults)
        self.menu_bar.quit_act.triggered.connect(self.close)
        self.update_reset_button_state()

        self.update_reset_button_state()

        # Setup the left panel of the screen 
        left_col = QWidget(objectName="LeftPanel")
        left_layout = QVBoxLayout(left_col)
        left_layout.setContentsMargins(12, 12, 12, 12)
        left_layout.setSpacing(12)

        self.video_player = VideoPlayer(parent=self)
        self.video_player.setMinimumSize(720, 405)
        self.video_player.stop_requested.connect(self.stop_analysis)
        self.video_player.set_analysis_allowed(True)
        left_layout.addWidget(self.video_player)

        self._connect_roi_signal()
        
        # Setup the bottom box with buttons
        bottom_box = QFrame(objectName="BottomPanel")
        bottom_box.setFrameShape(QFrame.StyledPanel)
        bottom_box.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Expanding)

        bb_layout = QHBoxLayout(bottom_box)
        bb_layout.setContentsMargins(0, 0, 0, 0)
        bb_layout.setSpacing(8)

        def make_btn(text, obj_name, tooltip_text):
            b = QToolButton(self)
            b.setText(text)
            b.setObjectName(obj_name)
            b.setAutoRaise(False)
            b.setToolTip(tooltip_text)
            b.setCursor(Qt.PointingHandCursor)
            b.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)  # equal widths
            return b

        buttons = [
            make_btn("Upload Video", "UploadButton", "Select a video file from your computer"),
            make_btn("Analysis Settings", "SettingsButton", "Change analysis settings"),
            make_btn("ROI mode", "RoiButton", "Set the region of interest"),
            make_btn("Export", "ExportButton", "Export analysis"),
        ]

        for b in buttons:
            bb_layout.addWidget(b)

        self.upload_btn = next(b for b in buttons if b.objectName() == "UploadButton")
        self.upload_btn.clicked.connect(self.choose_video)

        self.settings_btn = next(b for b in buttons if b.objectName() == "SettingsButton")
        self.settings_btn.clicked.connect(self.open_settings_dialog)

        self.roi_btn = next(b for b in buttons if b.objectName() == "RoiButton")
        self.roi_btn.setCheckable(True)
        self.roi_btn.setEnabled(False)
        self.roi_btn.toggled.connect(self.toggle_roi_mode) 

        self.export_btn =  next(b for b in buttons if b.objectName() == "ExportButton")
        self.export_btn.setEnabled(False)

        # --- ROI menu sync ---
        self.menu_bar.roi_act.setEnabled(False)
        self.menu_bar.roi_act.triggered.connect(self.roi_btn.setChecked)

        left_layout.addWidget(bottom_box)
        left_layout.setStretchFactor(self.video_player, 1)

        # Right side panel (1/5 width)
        right_panel = QFrame()
        right_panel.setObjectName("RightPanel")
        right_panel.setFrameShape(QFrame.StyledPanel)
        right_panel.setMinimumWidth(250)

        rp_layout = QVBoxLayout(right_panel)
        rp_layout.setContentsMargins(12, 12, 12, 12)
        rp_layout.setSpacing(6)

        header = QLabel("Analysis summary", right_panel)
        header.setObjectName("RightPanelHeader")
        rp_layout.addWidget(header)

        self.summary_unavailable_title = QLabel("Summary unavailable", right_panel)
        self.summary_unavailable_title.setObjectName("NoSummaryTtile")
        rp_layout.addWidget(self.summary_unavailable_title)

        self.summary_unavailable_text = QLabel(
            "Open Analysis Settings to enable velocity metrics",
            right_panel
        )
        self.summary_unavailable_text.setWordWrap(True)
        self.summary_unavailable_text.setObjectName("NoSummaryValue")
        rp_layout.addWidget(self.summary_unavailable_text)
        
        # --- Mean speed ---
        self.mean_title = QLabel("Mean speed", right_panel)
        self.mean_title.setProperty("class", "MetricLabelTitle")
        rp_layout.addWidget(self.mean_title)

        self.mean_speed_value = QLabel("-", right_panel)
        self.mean_speed_value.setProperty("class", "MetricValue")
        rp_layout.addWidget(self.mean_speed_value)

        # --- Max speed ---
        self.max_title = QLabel("Max speed", right_panel)
        self.max_title.setProperty("class", "MetricLabelTitle")
        rp_layout.addWidget(self.max_title)

        self.max_speed_value = QLabel("-", right_panel)
        self.max_speed_value.setProperty("class", "MetricValue")
        rp_layout.addWidget(self.max_speed_value)

        rp_layout.addStretch(1)

        # --- Line speeds ---
        self.line_speeds_title = QLabel("Line ROI speeds", right_panel)
        self.line_speeds_title.setProperty("class", "MetricLabelTitle")
        rp_layout.addWidget(self.line_speeds_title)

        line_speeds_container = QWidget(right_panel)
        line_speeds_container.setObjectName("LineSpeedsContainer")

        self._line_speeds_layout = QVBoxLayout(line_speeds_container)
        self._line_speeds_layout.setContentsMargins(0, 0, 0, 0)
        self._line_speeds_layout.setSpacing(1)

        rp_layout.addWidget(line_speeds_container)

        self.line_speeds_title.hide()
        line_speeds_container.hide()
        self._line_speeds_container = line_speeds_container

        container = QWidget()
        container_layout = QHBoxLayout(container)
        container_layout.setContentsMargins(0, 0, 0, 0)
        container_layout.setSpacing(0)

        container_layout.addWidget(left_col)
        container_layout.addWidget(right_panel)

        right_panel.setFixedWidth(200)

        app_layout.addWidget(container, 1)
        outer_layout.addWidget(app_frame, 1)

        # Central widget
        self.setCentralWidget(outer)
        
        # add status bar to bottom of screen
        self.status = QStatusBar(self)
        self.status.setObjectName("AppStatusBar")
        self.status.setContentsMargins(4, 0, 6, 0)
        self.status.setMinimumHeight(28)
        app_layout.addWidget(self.status)

        self.status_label = QLabel("No video loaded", self.status)
        self.status_label.setObjectName("StatusText")
        self.status_label.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        self.status.addWidget(self.status_label, 1)

        # Add sie grip handle to the status bar
        self.status.setSizeGripEnabled(False)
        self.size_grip = CornerGrip(self, self._ico_grip)
        self.size_grip.setObjectName("GripIcon")
        self.size_grip.setAutoRaise(True)
        self.size_grip.setToolTip("Resize")
        self.size_grip.setIconSize(QSize(18, 18)) 
        self.size_grip.setFixedSize(16, 16)
        self.status.addPermanentWidget(self.size_grip, 0) 
        
        self.video_player.analysis_started.connect(self._on_analysis_started)

        self.video_player.analysis_paused.connect(
            lambda: self._set_status("Analysis paused", baseline=True)
        )
        self.video_player.roi_invalid.connect(
            lambda msg: self._set_status(msg, force=True)
        )

        self._update_velocity_visibility()

        self.resize(1000, 600)

    def _on_analysis_started(self):
        self._set_status("Analysis started", baseline=True)

    def _update_velocity_visibility(self):
        has_settings = bool(self._settings_values)

        if self._summary_enabled_prev is None:
            self._summary_enabled_prev = has_settings

        became_enabled = (has_settings and not self._summary_enabled_prev)
        became_disabled = (not has_settings and self._summary_enabled_prev)

        if became_enabled:
            self._mean_history.clear()
            self._max_history.clear()
            self._line_s_ref = None
            self._line_history = []
            self._line_display_values = None
            self._line_frame_count = 0
            
        if became_disabled:
            self._clear_line_speeds()
            self.mean_speed_value.setText("-")
            self.max_speed_value.setText("-")

        self._summary_enabled_prev = has_settings

        self.summary_unavailable_title.setVisible(not has_settings)
        self.summary_unavailable_text.setVisible(not has_settings)

        self.mean_title.setVisible(has_settings)
        self.mean_speed_value.setVisible(has_settings)
        self.max_title.setVisible(has_settings)
        self.max_speed_value.setVisible(has_settings)

        if not has_settings:
            self.line_speeds_title.hide()
            self._line_speeds_container.hide()



    def _apply_calibration_to_worker(self):
        if not self.piv_controller or not self.piv_controller.worker:
            return

        calib = None
        if self._settings_values:
            try:
                calib = {
                    "height_m": float(self._settings_values.get("ground_height_m", "")),
                    "sensor_width_mm": float(self._settings_values.get("sensor_width_mm", "")),
                    "focal_length_mm": float(self._settings_values.get("focal_length_mm", "")),
                }
            except (KeyError, ValueError):
                calib = None

        self.piv_controller.set_calibration(calib)

    def stop_analysis(self):
        if self.piv_controller is not None:
            self.piv_controller.stop()

        if self.roi_btn.isChecked():
            self.roi_btn.setChecked(False)
        else:
            if self.piv_controller and self.piv_controller.worker:
                self.piv_controller.worker.set_roi(None)

        self._mean_history.clear()
        self._max_history.clear()
        self.mean_speed_value.setText("-")
        self.max_speed_value.setText("-")

        self._line_s_ref = None
        self._line_history = []
        self._line_display_values = None
        self._line_frame_count = 0
        self._clear_line_speeds()

        self.video_player.reset_after_stop()
        self._set_status(
            "Analysis stopped | Ready to run again",
            baseline=True,
            force=True,
        )
    
    def closeEvent(self, event):
        if self.piv_controller is not None:
            self.piv_controller.stop()
        super().closeEvent(event)

    def open_settings_dialog(self):
        dialog = SettingsDialog(self, initial_values=self._settings_values)
        dialog.set_store(self.settings_store)

        if dialog.exec() == QDialog.Accepted:
            values = dialog.values() or {}
            self._settings_values = values
            self.settings_store.upsert_preset("Last used", values)
            self.video_player.set_analysis_allowed(True)

            self._update_velocity_visibility()
            self._apply_calibration_to_worker()

    def _set_roi_ui_active(self, active: bool):
        """When ROI mode is active: disable buttons, show hint in status bar"""
        self.upload_btn.setEnabled(not active)
        self.settings_btn.setEnabled(not active)

        if hasattr(self, "menu_bar"):
            self.menu_bar.video_act.setEnabled(not active)
            self.menu_bar.analyse_act.setEnabled(not active)

            self.menu_bar.config_act.setEnabled(not active)
            has_config = self._config_values is not None
            self.menu_bar.reset_btn.setEnabled(not active and has_config)

        if active:
            self._status_roi_active = True
            self._set_status(
                f"ROI mode ON ({'Rectangle' if self._roi_shape == 'rect' else 'Line'}) "
                f"- click and drag on the video",
                force=True,
            )
        else:
            self._status_roi_active = False
            self._set_status(self._status_baseline, force=True)

    def _set_status(self, text: str, *, baseline: bool = False, force: bool = False):
        if baseline:
            self._status_baseline = text
        
        if self._status_roi_active and not force:
            return
        
        self.status_label.setText(text)

    def toggle_roi_mode(self, checked: bool):
        """Toggle ROI mode on the video player"""

        if hasattr(self, "menu_bar"):
            self.menu_bar.roi_act.setChecked(checked)

        if checked:
            self.roi_btn.setToolTip("Turn off ROI mode")
            self.video_player.set_roi_mode(self._roi_shape)
            self._set_roi_ui_active(True)

            if self._roi_shape != "line":
                self._line_s_ref = None
                self._line_history = []
                self._clear_line_speeds()
        else:
            self.roi_btn.setToolTip("Turn on ROI mode")
            self.video_player.set_roi_mode(None)
            self._set_roi_ui_active(False)

            if self.piv_controller and self.piv_controller.worker:
                self.piv_controller.worker.set_roi(None)

            self._line_s_ref = None
            self._line_history = []
            self._line_display_values = None
            self._clear_line_speeds()
    
    def _connect_roi_signal(self):
        self.video_player.roi_selected.connect(self.on_roi_selected)
        self.video_player.roi_shape_changed.connect(self.on_roi_shape_changed)

    def on_roi_selected(self, roi: dict):
        """Receive the ROI in video pixel coordinates"""
        print("ROI selected", roi)
        
        if self.piv_controller and self.piv_controller.worker:
            self.piv_controller.worker.set_roi(roi)

        if self._status_roi_active:
            self._set_status(
                f"ROI mode ON ({'Rectangle' if self._roi_shape == 'rect' else 'Line'}) "
                f"- click and drag on the video",
                force=True,
            )

    def on_roi_shape_changed(self, shape: str):
        self._roi_shape = shape

        if self.roi_btn.isChecked():
            self._set_roi_ui_active(True)

            if shape != "line":
                self._line_s_ref = None
                self._line_history = []
                self._line_display_values = None
                self._clear_line_speeds()
        else:
            self._line_s_ref = None
            self._line_history = []
            self._line_display_values = None
            self._clear_line_speeds()

    def _smooth_line_display(self, new_samples: list[float]) -> list[float]:
        """Extra smoothing for UI display of line speeds"""
        if not new_samples:
            self._line_display_values = None
            return []

        if self._line_display_values is None or len(self._line_display_values) != len(new_samples):
            self._line_display_values = list(new_samples)
        else:
            a = LINE_DISPLAY_ALPHA
            self._line_display_values = [
                (1 - a) * old + a * new
                for old, new in zip(self._line_display_values, new_samples)
            ]

        return self._line_display_values

    def _clear_line_speeds(self):
        if not hasattr(self, "_line_speeds_layout"):
            return

        while self._line_speeds_layout.count():
            item = self._line_speeds_layout.takeAt(0)
            w = item.widget()
            if w is not None:
                w.deleteLater()

        # hide when empty
        if hasattr(self, "line_speeds_title"):
            self.line_speeds_title.hide()
        if hasattr(self, "_line_speeds_container"):
            self._line_speeds_container.hide()
        
        self._line_display_values = None

    def _format_line_speed(self, vel: float, units: str | None) -> str:
        txt = f"{abs(vel):.2f}"
        if units:
            txt += f" {units}"
        return txt

    def _update_line_speeds(self, samples: list[float], units: str | None):
        self._clear_line_speeds()

        if not samples:
            return

        self.line_speeds_title.show()
        self._line_speeds_container.show()

        for vel in samples:
            label = QLabel(self._format_line_speed(vel, units), self._line_speeds_container)
            label.setProperty("class", "SmallerMetricValue")
            self._line_speeds_layout.addWidget(label)

    @Slot()
    def choose_video(self):
        """Open file dialog and load the selected video."""

        path, _ = QFileDialog.getOpenFileName(
            self,
            "Select a video file",
            "",
            "Video Files (*.mp4 *.mov *.avi *.mkv *.m4v);;All Files (*.*)"
        )
        if not path:
            return

        self.video_player.set_source(path)
        self._set_status(f"Loading video: {path}", baseline=True)

        self.on_video_loaded(path)

    @Slot()
    def choose_config_file(self):
        """Open file dialog and let the user select a config file (JSON/YAML)."""

        path, _ = QFileDialog.getOpenFileName(
            self,
            "Select a config file",
            "",
            "Config Files (*.json *.yaml *.yml);;JSON Files (*.json);;YAML Files (*.yaml *.yml);;All Files (*.*)"
        )
        if not path:
            return
        
        try:
            config_name, config_dict = load_validate(path)

            self.curr_piv_config_name = config_name
            self.curr_piv_config = config_dict

            self.piv_config.set_config(config_dict)
            self._config_values = config_dict

            self._set_status(f"Loaded PIV config: {config_name}", baseline=True)
            self.update_reset_button_state()
            print("Applied PIV config:", config_dict)

        except Exception as e:
            msg = f"Could not load PIV config file:\n{e}"
            print("Config load error:", e)
            self._set_status("Config file invalid – see error message", force=True)
            QMessageBox.critical(self, "Invalid PIV config file", msg)
            return

    def reset_to_defaults(self):
        """Reset PIV config back to the built-in default."""
        self.curr_piv_config_name = "default"
        self.curr_piv_config = DEFAULT_PIV_CONFIG.copy()

        self.piv_config.set_config(DEFAULT_PIV_CONFIG)

        # No active external config anymore
        self._config_values = None
        self.update_reset_button_state()

        self._set_status("PIV config reset to defaults", baseline=True)

    def update_reset_button_state(self):
        """Reset button only visible whne valid config file has been loaded"""
        has_config = self._config_values is not None
        self.menu_bar.reset_btn.setVisible(has_config)
        self.menu_bar.reset_btn.setEnabled(has_config)

    @Slot()
    def on_analysis_finished(self):
        self._set_status("Analysis finished", baseline=True)

    @Slot(str)
    def on_video_loaded(self, path: str):
        if self.piv_controller is not None:
            try:
                self.piv_controller.stop()
            except AttributeError:
                pass
            self.piv_controller = None
        
        self.piv_controller = PIVController(path, self.piv_config)
        worker = self.piv_controller.worker
        
        calib = None
        if self._settings_values:
            try:
                calib = {
                    "height_m": float(self._settings_values.get("ground_height_m", "")),
                    "sensor_width_mm": float(self._settings_values.get("sensor_width_mm", "")),
                    "focal_length_mm": float(self._settings_values.get("focal_length_mm", "")),
                }
            except (KeyError, ValueError) as e:
                print("Calibration not applied:", e)
                calib = None

        if calib is not None:
            self.piv_controller.set_calibration(calib)

        self._update_velocity_visibility()
        
        self.piv_controller.finished.connect(self.on_analysis_finished)
        self.video_player.attach_piv_controller(self.piv_controller)

        self.piv_controller.worker.progress.connect(self.on_analysis_progress_ui)
        self.piv_controller.worker.progress.connect(self.video_player.on_analysis_progress)

        self._set_status(f"Loaded video: {path}", baseline=True)

        self.roi_btn.setEnabled(True)

        if hasattr(self, "menu_bar"):
            self.menu_bar.roi_act.setEnabled(True)

    @Slot(dict)
    def on_analysis_progress_ui(self, info: dict):
        if not self._settings_values:
            self._update_velocity_visibility()
            return

        if not self._roi_min_set:
            min_roi = info.get("min_roi_size")
            if min_roi:  # not None / not 0
                self.video_player.set_min_roi_size(min_roi)
                self._roi_min_set = True

        mean_v = info.get("mean_velocity", None)
        max_v = info.get("max_velocity", None)
        units = info.get("velocity_units", None)

        if mean_v is not None:
            self._mean_history.append(mean_v)
            if len(self._mean_history) > SMOOTH_WINDOW:
                self._mean_history.pop(0)
            mean_smoothed = sum(self._mean_history) / len(self._mean_history)
        else:
            self._mean_history.clear()
            mean_smoothed = None

        if max_v is not None:
            self._max_history.append(max_v)
            if len(self._max_history) > SMOOTH_WINDOW:
                self._max_history.pop(0)
            max_smoothed = sum(self._max_history) / len(self._max_history)
        else:
            self._max_history.clear()
            max_smoothed = None

        self.mean_speed_value.setText(f"{mean_smoothed:.2f} {units}" if mean_smoothed is not None else "-")
        self.max_speed_value.setText(f"{max_smoothed:.2f} {units}" if max_smoothed is not None else "-")

        # --- Line ROI speed profile ---
        roi_type = info.get("roi_type")
        if roi_type == "line":
            s = info.get("line_profile_s") or []
            v = info.get("line_profile_v") or []

            if s and v:
                if self._line_s_ref is None or len(self._line_s_ref) != len(s):
                    self._line_s_ref = list(s)
                    self._line_history = []

                self._line_history.append(list(v))
                if len(self._line_history) > LINE_SMOOTH_WINDOW:
                    self._line_history.pop(0)

                v_smoothed = [sum(vals) / len(vals) for vals in zip(*self._line_history)]

                # only updae UI every N frames
                self._line_frame_count += 1
                if self._line_frame_count % LINE_FRAME_SKIP != 0:
                    return
                
                # downsample to same n as before
                s_sorted_pairs = sorted(zip(self._line_s_ref, v_smoothed), key=lambda p: p[0])
                s_sorted = [p[0] for p in s_sorted_pairs]
                v_sorted = [p[1] for p in s_sorted_pairs]

                s0 = s_sorted[0]
                s_rel = [sv - s0 for sv in s_sorted]
                L = s_rel[-1]

                n = min(DISPLAY_SAMPLES, len(s_rel))
                if n <= 1 or L <= 1e-6:
                    samples = [v_sorted[0]]
                else:
                    step = L / (n - 1)
                    target_positions = [i * step for i in range(n)]
                    samples: list[float] = []

                    for t in target_positions:
                        best_idx = 0
                        best_dist = float("inf")
                        for idx, s_val in enumerate(s_rel):
                            d = abs(s_val - t)
                            if d < best_dist:
                                best_dist = d
                                best_idx = idx
                        samples.append(v_sorted[best_idx])

                ui_samples = self._smooth_line_display(samples)
                self._update_line_speeds(ui_samples, units)
            else:
                self._line_s_ref = None
                self._line_history = []
                self._line_display_values = None
                self._clear_line_speeds()
        else:
            self._line_s_ref = None
            self._line_history = []
            self._line_display_values = None
            self._clear_line_speeds()
