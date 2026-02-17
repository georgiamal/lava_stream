from __future__ import annotations

from PySide6.QtCore import Qt, QSize, QPoint, QEvent, Slot
from PySide6.QtGui import QIcon, QPixmap, QMouseEvent
from PySide6.QtWidgets import QWidget, QLabel, QHBoxLayout, QToolButton, QSizePolicy


class TitleBar(QWidget):
    def __init__(self, window):
        super().__init__(window)
        self.win = window
        self.setObjectName("TitleBar")
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.setFixedHeight(38)

        # geometry/state tracking
        self._normal_geom = None
        self._dragging = False
        self._drag_offset = QPoint()

        layout = QHBoxLayout(self)
        layout.setContentsMargins(6, 0, 0, 0)
        layout.setSpacing(0)

        # Icons
        self._ico_minimize = QIcon(":/icons/minimize.svg")
        self._ico_maximize = QIcon(":/icons/maximize.svg")
        self._ico_restore = QIcon(":/icons/restore.svg")
        self._ico_close = QIcon(":/icons/close.svg")

        # logo
        self.logo_lbl = QLabel(self)
        self.logo_lbl.setObjectName("Logo")
        self.logo_lbl.setAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        self.logo_lbl.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)

        self._logo_src = QPixmap(":/images/logo.png")
        
        layout.addWidget(self.logo_lbl)
        layout.addStretch(1)

        # Window control buttons 
        self.min_btn = self._icon_btn("Min", self._ico_minimize, "Minimize", self._on_minimize)
        self.max_btn = self._icon_btn("Max", self._ico_maximize, "Maximize", self._on_toggle_max_restore)
        self.close_btn = self._icon_btn("Close", self._ico_close, "Close", self.win.close)

        layout.addWidget(self.min_btn)
        layout.addWidget(self.max_btn)
        layout.addWidget(self.close_btn)

        self.win.installEventFilter(self)

        self._apply_logo_scale()

    def _icon_btn(self, obj_name: str, icon: QIcon, tooltip: str, slot):
        b = QToolButton(self)
        b.setObjectName(obj_name)
        b.setAutoRaise(True)
        b.setIcon(icon)
        b.setIconSize(QSize(18, 18))
        b.setFixedSize(40, 38)
        b.setToolTip(tooltip)
        b.setCursor(Qt.PointingHandCursor)
        b.clicked.connect(slot)
        return b

    def _apply_logo_scale(self):
        if self._logo_src.isNull():
            self.logo_lbl.clear()
            return
        
        target_h = max(20, int(self.height() * 0.8))
        scaled = self._logo_src.scaledToHeight(
            target_h,
            Qt.SmoothTransformation
        )
        self.logo_lbl.setPixmap(scaled)
        self.logo_lbl.setFixedSize(scaled.size())

    @Slot()
    def _on_minimize(self):
        self.win.showMinimized()

    @Slot()
    def _on_toggle_max_restore(self):
        if self.win.isMaximized():
            # restore
            self.win.showNormal()
            if self._normal_geom:
                self.win.setGeometry(self._normal_geom)
            self.max_btn.setIcon(self._ico_maximize)
            self.max_btn.setToolTip("Maximize")
        else:
            # save current normal geometry once and maximize
            if not self.win.isMaximized():
                self._normal_geom = self.win.geometry()
            self.win.showMaximized()
            self.max_btn.setIcon(self._ico_restore)
            self.max_btn.setToolTip("Restore")

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self._apply_logo_scale()

    def mousePressEvent(self, e: QMouseEvent):
        if e.button() == Qt.LeftButton:
            # don't start a drag when pressing on the window control buttons
            child = self.childAt(e.position().toPoint())
            if child in (self.min_btn, self.max_btn, self.close_btn):
                return super().mousePressEvent(e)

            # don't drag while maximized
            if not self.win.isMaximized():
                self._dragging = True
                self._drag_offset = e.globalPosition().toPoint() - self.win.frameGeometry().topLeft()
                e.accept()
                return
        super().mousePressEvent(e)

    def mouseMoveEvent(self, e: QMouseEvent):
        if self._dragging:
            # manual move of the top-level window
            self.win.move(e.globalPosition().toPoint() - self._drag_offset)
            e.accept()
            return
        super().mouseMoveEvent(e)

    def mouseReleaseEvent(self, e: QMouseEvent):
        self._dragging = False
        super().mouseReleaseEvent(e)

    def mouseDoubleClickEvent(self, e: QMouseEvent):
        if e.button() == Qt.LeftButton:
            self._on_toggle_max_restore()
            e.accept()
            return
        super().mouseDoubleClickEvent(e)

    def eventFilter(self, obj, e):
        if obj is self.win and e.type() == QEvent.WindowStateChange:
            if self.win.isMaximized():
                self.max_btn.setIcon(self._ico_restore)
                self.max_btn.setToolTip("Restore")
            else:
                self.max_btn.setIcon(self._ico_maximize)
                self.max_btn.setToolTip("Maximize")
        return super().eventFilter(obj, e)
