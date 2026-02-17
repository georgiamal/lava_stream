# ui/menuBar.py
from PySide6.QtWidgets import QMenuBar, QMenu
from PySide6.QtCore import Qt
from PySide6.QtGui import QAction

class LavaMenu(QMenu):
    def __init__(self, title: str, parent=None):
        super().__init__(title, parent)
        self.setMouseTracking(True)
        self.setCursor(Qt.ArrowCursor)

    def mouseMoveEvent(self, event):
        act = self.actionAt(event.pos())
        if act is not None and act.isEnabled():
            self.setCursor(Qt.PointingHandCursor)
        else:
            self.setCursor(Qt.ArrowCursor)
        super().mouseMoveEvent(event)

class MenuBar(QMenuBar):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setCursor(Qt.ArrowCursor)
        self.setMouseTracking(True)

        file_menu = self._make_menu("File")
        edit_menu = self._make_menu("Edit")
        settings_menu = self._make_menu("Settings")
        tools_menu = self._make_menu("Tools")
        help_menu = self._make_menu("Help")

        # Actions
        self.video_act = QAction("Upload Video", self)
        self.video_act.setShortcut("Ctrl+O")
        self.video_act.setShortcutContext(Qt.ApplicationShortcut)

        self.quit_act = QAction("Quit", self)
        self.quit_act.setShortcut("Ctrl+Q")
        self.quit_act.setShortcutContext(Qt.ApplicationShortcut)

        self.roi_act = QAction("ROI mode", self)
        self.roi_act.setCheckable(True)

        self.analyse_act = QAction("Analysis Settings", self)
        self.config_act = QAction("Upload Config File", self)
        self.reset_btn = QAction("Reset to Default Settings", self)
        self.guide_act = QAction("User Guide", self)

        # Add to menus
        file_menu.addAction(self.video_act)
        file_menu.addSeparator()
        file_menu.addAction(self.quit_act)

        settings_menu.addAction(self.analyse_act)
        settings_menu.addSeparator()
        settings_menu.addAction(self.config_act)
        settings_menu.addAction(self.reset_btn)

        tools_menu.addAction(self.roi_act)

        help_menu.addAction(self.guide_act)

    def _make_menu(self, title: str) -> QMenu:
        """Make all menu items have a hand cursor"""

        menu = LavaMenu(title, self)
        self.addMenu(menu)
        return menu
    
    def mouseMoveEvent(self, event):
        act = self.actionAt(event.pos())
        if act is not None and act.isEnabled():
            self.setCursor(Qt.PointingHandCursor)
        else:
            self.setCursor(Qt.ArrowCursor)
        super().mouseMoveEvent(event)

    def leaveEvent(self, event):
        self.setCursor(Qt.ArrowCursor)
        super().leaveEvent(event)