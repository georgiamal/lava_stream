from PySide6.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QLabel, QRadioButton, QPushButton, QSpacerItem, QSizePolicy
from PySide6.QtCore import Qt, QPoint, Signal

class RoiOverlay(QWidget):
    shape_changed = Signal(str) 

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("RoiOverlay")
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.setWindowFlag(Qt.FramelessWindowHint)
        self.setAutoFillBackground(True)

        self.setMinimumWidth(140)
        self.setMinimumHeight(90)

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # --- Header bar ---
        title_bar = QWidget(self)
        title_bar.setObjectName("RoiOverlayTitleBar")
        title_bar.setAttribute(Qt.WA_StyledBackground, True)
        tb_layout = QHBoxLayout(title_bar)
        tb_layout.setContentsMargins(8, 4, 8, 4)
        tb_layout.setSpacing(4)

        title = QLabel("ROI mode", title_bar)
        title.setObjectName("RoiOverlayTitle")
        tb_layout.addWidget(title)
        tb_layout.addStretch(1)

        root.addWidget(title_bar)

        # --- Body ---
        body = QWidget(self)
        body.setObjectName("RoiOverlayBody")
        body.setAttribute(Qt.WA_StyledBackground, True) 
        body_layout = QVBoxLayout(body)
        body_layout.setContentsMargins(12, 8, 8, 8)
        body_layout.setSpacing(4)

        self.rect_radio = QRadioButton("Rectangle", body)
        self.rect_radio.setObjectName("RoiRectRadio") 
        self.line_radio = QRadioButton("Line", body)
        self.line_radio.setObjectName("RoiLineRadio")
        self.rect_radio.setChecked(True)

        body_layout.addWidget(self.rect_radio)
        body_layout.addWidget(self.line_radio)
        body_layout.addSpacing(2)

        root.addWidget(body)

        self.rect_radio.toggled.connect(self._on_shape_changed)
        self.line_radio.toggled.connect(self._on_shape_changed)

        self._drag_start: QPoint | None = None

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self._drag_start = event.globalPosition().toPoint() - self.frameGeometry().topLeft()

    def mouseMoveEvent(self, event):
        if self._drag_start is not None:
            new_pos = event.globalPosition().toPoint() - self._drag_start
            self.move(new_pos)

    def mouseReleaseEvent(self, event):
        self._drag_start = None

    def _on_shape_changed(self, checked: bool):
        if not checked:
            return
        shape = "rect" if self.rect_radio.isChecked() else "line"
        self.shape_changed.emit(shape)