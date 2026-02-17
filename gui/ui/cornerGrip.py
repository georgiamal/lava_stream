from PySide6.QtCore import Qt, QPoint
from PySide6.QtWidgets import QToolButton
from PySide6.QtGui import QIcon

class CornerGrip(QToolButton):
    def __init__(self, parent=None, icon: QIcon | None = None):
        super().__init__(parent)
        if icon:
            self.setIcon(icon)
        self.setFixedSize(16, 16)      # tweak to taste
        self.setCursor(Qt.SizeFDiagCursor)
        self.setAutoRaise(True)
        self.setToolTip("Resize")

        self._press_pos = None
        self._start_size = None

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            # Preferred on Qt 6: ask the window system to perform a “bottom-right” resize.
            wh = self.window().windowHandle()
            if wh is not None:
                try:
                    wh.startSystemResize(Qt.BottomEdge | Qt.RightEdge)
                    return
                except Exception:
                    pass  # fall back to manual if not supported

            # Fallback manual resize
            self._press_pos = e.globalPosition().toPoint()
            self._start_size = self.window().size()
        super().mousePressEvent(e)

    def mouseMoveEvent(self, e):
        if self._press_pos is not None and self._start_size is not None:
            delta = e.globalPosition().toPoint() - self._press_pos
            new_w = max(400, self._start_size.width() + delta.x())
            new_h = max(300, self._start_size.height() + delta.y())
            self.window().resize(new_w, new_h)

    def mouseReleaseEvent(self, e):
        self._press_pos = None
        self._start_size = None
        super().mouseReleaseEvent(e)
