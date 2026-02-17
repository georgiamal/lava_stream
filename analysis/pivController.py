from PySide6.QtCore import QObject, QThread, Signal
from analysis.pivWorker import PIVWorker

class PIVController(QObject):
    frame_ready = Signal(object)
    finished = Signal()

    def __init__(self, video_path, settings_obj):
        super().__init__()
        self.thread = QThread(self)
        self.worker = PIVWorker(video_path, settings_obj)
        self.worker.moveToThread(self.thread)

        self.worker.frame_ready.connect(self.frame_ready)
        self.worker.finished.connect(self._on_finished)
        
        self.thread.started.connect(self.worker.run)

        self._started = False
        self._paused = False
        self._stopped_by_user = False

    def _on_finished(self):
        # video naturally ended

        if not self._stopped_by_user:
            if self.thread.isRunning():
                self.thread.quit()
                self.thread.wait()
            self.finished.emit()

        self._started = False
        self._paused = False
        self._stopped_by_user = False

    def start(self):
        if not self._started:
            self._started = True
            self._paused = False
            self._stopped_by_user = False
            self.thread.start()
        else:
            self.set_paused(False)

    def stop(self):
        if not self._started:
            return
        
        self._stopped_by_user = True
        self.worker.stop()

        if self.thread.isRunning():
            self.thread.quit()
            self.thread.wait()

        self._started = False
        self._paused = False

    def set_paused(self, paused: bool):
        self._paused = paused
        self.worker.set_paused(paused)

    def toggle_pause(self):
        self.set_paused(not self._paused)

    def set_calibration(self, calibration: dict):
        """
        calibration = {
            "height_m": float,
            "sensor_width_mm: float,
            "focal_length_mm: float,
        }
        """
        if self.worker:
            self.worker.set_calibration(calibration)