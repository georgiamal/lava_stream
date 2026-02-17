from PySide6.QtCore import Qt, QSize
from PySide6.QtWidgets import (
    QDialog, QWidget,
    QVBoxLayout, QHBoxLayout,
    QLabel, QToolButton, QSizePolicy,
    QGraphicsBlurEffect, QMainWindow
)
from PySide6.QtGui import QIcon

class BaseDialog(QDialog):
    def __init__(self, title: str, parent=None, obj_name: str = "BaseDialog"):
        super().__init__(parent)

        self.setObjectName(obj_name)
        self.setModal(True)
        self.setWindowFlag(Qt.FramelessWindowHint, True)
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.setMinimumWidth(420)

        self._blur_target = None
        if parent is not None:
            if isinstance(parent, QMainWindow):
                cw = parent.centralWidget()
                if cw is not None:
                    self._blur_target = cw
            elif isinstance(parent, QWidget):
                self._blur_target = parent

        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)

        # --- Title  Bar ---
        title_bar_widget = QWidget(self)
        title_bar_widget.setObjectName(f"{obj_name}TitleBar")
        title_bar_widget.setFixedHeight(36)

        title_bar = QHBoxLayout(title_bar_widget)
        title_bar.setContentsMargins(12, 0, 6, 0)
        title_bar.setSpacing(6)

        title_label = QLabel(title, self)
        title_label.setObjectName(f"{obj_name}Title")

        close_btn = QToolButton(self)
        close_btn.setObjectName(f"{obj_name}CloseButton")
        close_btn.setAutoRaise(False)
        close_btn.setIcon(QIcon(":/icons/close.svg"))
        close_btn.setCursor(Qt.PointingHandCursor)
        close_btn.setIconSize(QSize(18, 18)) 
        close_btn.clicked.connect(self.reject)

        title_bar.addWidget(title_label)
        title_bar.addStretch(1)
        title_bar.addWidget(close_btn)

        main_layout.addWidget(title_bar_widget)

        # --- Content Area ---
        self._content = QWidget(self)
        self._content.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)

        self.content_layout = QVBoxLayout(self._content)
        self.content_layout.setContentsMargins(12, 12, 12, 12)
        self.content_layout.setSpacing(12)

        main_layout.addWidget(self._content)

        self._blur_effect = None

    def _apply_blur(self):
        if self._blur_target is None:
            return
        effect = QGraphicsBlurEffect(self._blur_target)
        effect.setBlurRadius(8)  # soft blur
        self._blur_target.setGraphicsEffect(effect)
        self._blur_effect = effect

    def _clear_blur(self):
        if self._blur_target is None:
            return
        self._blur_target.setGraphicsEffect(None)
        self._blur_effect = None

    def exec(self) -> int:
        # Override exec() to add/remove blur 
        self._apply_blur()
        try:
            return super().exec()
        finally:
            self._clear_blur()