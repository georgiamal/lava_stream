from PySide6.QtCore import Qt, QPointF, QRectF, Signal
from PySide6.QtWidgets import QWidget
from PySide6.QtGui import QPainter, QPen, QImage, QColor

class RoiVideo(QWidget):
    roi_committed = Signal(dict)
    roi_invalid = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("VideoSurface")

        self._frame: QImage | None = None

        self._roi_mode: str | None = None
        self._dragging = False
        self._p1_widget: QPointF | None = None
        self._p2_widget: QPointF | None = None

        self._last_p1_widget: QPointF | None = None
        self._last_p2_widget: QPointF | None = None

        self._current_roi_type: str | None = None

        self._min_rect_size: float = 0.0
        self._min_line_length: float = 0.0

    def set_frame(self, img: QImage | None):
        """Set the image to display"""
        self._frame = img
        self.update()

    def clear_frame(self):
        self._frame = None
        self._p1_widget = None
        self._p2_widget = None
        self._last_p1_widget = None
        self._last_p2_widget = None
        self._current_roi_type = None 
        self.update()

    def set_roi_mode(self, mode: str | None):
        """ Mode can either be a line or a rectangle"""
        self._roi_mode = mode
        self._dragging = False
        self._p1_widget = None
        self._p2_widget = None

        if mode is None:
            self._last_p1_widget = None
            self._last_p2_widget = None
            self._current_roi_type = None

        if mode:
            self.setCursor(Qt.CrossCursor)
        else:
            self.setCursor(Qt.ArrowCursor)
        
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.fillRect(self.rect(), Qt.black)

        if self._frame is not None:
            video_rect = self._video_rect()
            painter.drawImage(video_rect, self._frame)

            painter.setRenderHint(QPainter.Antialiasing)

        # 1) While dragging: show live preview (dashed)
        if self._dragging and self._p1_widget and self._p2_widget and self._roi_mode:
            pen = QPen(QColor("#00B7C3"), 2)
            pen.setStyle(Qt.DashLine)
            painter.setPen(pen)

            if self._roi_mode == "line":
                painter.drawLine(self._p1_widget, self._p2_widget)
            elif self._roi_mode == "rect":
                rect = QRectF(self._p1_widget, self._p2_widget).normalized()
                painter.drawRect(rect)

        # 2) Not dragging: show last committed ROI (solid)
        elif self._roi_mode and self._last_p1_widget and self._last_p2_widget and self._current_roi_type:
            pen = QPen(QColor("#00B7C3"), 2)
            pen.setStyle(Qt.SolidLine)
            painter.setPen(pen)

            if self._current_roi_type == "line":
                painter.drawLine(self._last_p1_widget, self._last_p2_widget)
            elif self._current_roi_type == "rect":
                rect = QRectF(self._last_p1_widget, self._last_p2_widget).normalized()
                painter.drawRect(rect)

    def set_min_sizes(self, pixels: float | None = None):
        "Updae minimum allowed ROI sizes in video pixels"
        if pixels is None:
            self._min_rect_size = 0.0
            self._min_line_length = 0.0
        else:
            val = float(pixels)
            self._min_rect_size = val
            self._min_line_length = val

    # --- Mouse Events ---
    def mousePressEvent(self, event):
        if self._roi_mode is None or self._frame is None:
            return
        if event.button() == Qt.LeftButton:
            self._dragging = True
            self._p1_widget = event.position()
            self._p2_widget = event.position()
            self.update()

    def mouseMoveEvent(self, event):
        if self._dragging:
            self._p2_widget = event.position()
            self.update()

    def mouseReleaseEvent(self, event):
        if self._dragging and event.button() == Qt.LeftButton:
            self._dragging = False
            self._p2_widget = event.position()
            self.update()
            self._commit_roi()

    # --- Coordinate Mapping ---
    def _video_rect(self) -> QRectF:
        """Rectangle inside the widget where the video image is"""

        if self._frame is None:
            return QRectF(self.rect())
        
        image_width = self._frame.width()
        image_height = self._frame.height()
        width = self.width()
        height = self.height()

        if image_width == 0 or image_height == 0 or width == 0 or height ==0:
            return QRectF(self.rect())
        
        scale = min(width/image_width, height/image_height)
        display_width = image_width * scale
        display_height = image_height * scale
        
        x0 = (width - display_width) / 2.0
        y0 = (height - display_height) / 2.0

        return QRectF(x0, y0, display_width, display_height)

    def _widget_to_video(self, p:QPointF) -> QPointF | None:
        """Map a widget point to video pixel coordinates"""

        if self._frame is None:
            return None
        
        video_rect = self._video_rect()
        if not video_rect.isValid() or video_rect.width() <= 0 or video_rect.height() <= 0:
            return None
        
        x = max(video_rect.left(), min(p.x(), video_rect.right()))
        y = max(video_rect.top(), min(p.y(), video_rect.bottom()))
        p = QPointF(x, y)

        x_rel = (p.x() - video_rect.left()) / video_rect.width()
        y_rel = (p.y() - video_rect.top()) / video_rect.height()

        x_vid = x_rel * self._frame.width()
        y_vid = y_rel * self._frame.height()

        x_vid = max(0.0, min(self._frame.width() - 1.0, x_vid))
        y_vid = max(0.0, min(self._frame.height() - 1.0, y_vid))

        return QPointF(x_vid, y_vid)
    
    def _commit_roi(self):
        if not (self._p1_widget and self._p2_widget and self._frame and self._roi_mode):
            return
        
        p1_video = self._widget_to_video(self._p1_widget)
        p2_video = self._widget_to_video(self._p2_widget)
        if p1_video is None or p2_video is None:
            return
        
        if self._roi_mode == "line":
            dx = p2_video.x() - p1_video.x()
            dy = p2_video.y() - p1_video.y()
            length = (dx*dx + dy*dy) ** 0.5

            if length < self._min_line_length:
                msg = f"Line ROI too short ({length:.1f}px), minimum is {self._min_line_length}px"
                print("RoiVideo:", msg)
                self.roi_invalid.emit(msg) 

                # RESTORE previous ROI shape if we had one
                if self._last_p1_widget and self._last_p2_widget:
                    self._p1_widget = self._last_p1_widget
                    self._p2_widget = self._last_p2_widget
                else:
                    self._p1_widget = None
                    self._p2_widget = None

                self.update()
                return
            
            roi = {
                "type": "line",
                "x1": p1_video.x(),
                "y1": p1_video.y(),
                "x2": p2_video.x(),
                "y2": p2_video.y(),
                "frame_width": self._frame.width(),
                "frame_height": self._frame.height(),
            }
        elif self._roi_mode == "rect":
            x1, y1 = p1_video.x(), p1_video.y()
            x2, y2 = p2_video.x(), p2_video.y()
            x = min(x1, x2)
            y = min(y1, y2)
            width = abs(x2 - x1)
            height = abs(y2 - y1)

            if width < self._min_rect_size or height < self._min_rect_size:
                msg = (f"Rectangle ROI too small "
                    f"({width:.1f}×{height:.1f}px), "
                    f"minimum is {self._min_rect_size}px")
                print("RoiVideo:", msg)
                self.roi_invalid.emit(msg)
                
                # RESTORE previous ROI shape if we had one
                if self._last_p1_widget and self._last_p2_widget:
                    self._p1_widget = self._last_p1_widget
                    self._p2_widget = self._last_p2_widget
                else:
                    self._p1_widget = None
                    self._p2_widget = None
                
                self.update()
                return

            roi = {
                "type": "rect",
                "x": x,
                "y": y,
                "width": width,
                "height": height,
                "frame_width": self._frame.width(),
                "frame_height": self._frame.height(),
            }
        else:
            return
        
        self._last_p1_widget = self._p1_widget
        self._last_p2_widget = self._p2_widget
        self._current_roi_type = roi["type"] 
        
        self.roi_committed.emit(roi)
