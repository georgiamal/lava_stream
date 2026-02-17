import warnings
warnings.filterwarnings('error', category=RuntimeWarning)

import sys
from subprocess import run

from PySide6.QtGui import QPalette, QColor, QIcon
from PySide6.QtWidgets import QApplication

from paths import resource_path, GUI_DIR
from gui.ui.mainWindow import MainWindow
import gui.resources_rc 

rc_path = GUI_DIR / "resources_rc.py"
qrc_path = GUI_DIR / "resources.qrc"

if not rc_path.exists():
    print("resources_rc.py missing — generating...")
    run(["pyside6-rcc", str(qrc_path), "-o", str(rc_path)])
    print("✓ resources_rc.py generated")

def load_qss(app):
    colors = {
        "@orange-main": "#CF5127",
        "@orange-accent": "#D97452",
        "@orange-hover": "#E56132",
        "@orange-pressed": "#B6471F",

        "@titlebtn-hover": "rgba(255,255,255,0.12)",
        "@titlebtn-pressed": "rgba(255,255,255,0.20)",
        "@close-hover": "#E04238",
        "@close-pressed": "#C0342C",

        "@neutral-900": "#121214",
        "@neutral-850": "#18181B",
        "@neutral-800": "#202024",
        "@neutral-750": "#2A2A30",
        "@neutral-700": "#2F2F35",
        "@neutral-600": "#444444",
        "@neutral-100": "#F1F1F3",

        "@text-primary":   "#E9E9EA",
        "@text-muted":     "#CBCBCB",
        "@text-disabled": "#8F8F96",
        "@text-secondary": "#B0B0B6",

        "@light-brown": "#988686",
        "@brown": "#5D4F4F"
    }
    
    parts = ["base.qss", "chrome.qss", "panels.qss", "video.qss", "buttons.qss", 
                "baseDialog.qss", "settingsDialog.qss", "roiOverlay.qss"]
    css = []
    for name in parts:
        text = resource_path("styles", name).read_text(encoding="utf-8")
        for key, val in colors.items():
            text = text.replace(key, val)
        css.append(text)

    app.setStyle("Fusion")
    app.setStyleSheet("\n\n".join(css))

def main():
    app = QApplication(sys.argv)
    load_qss(app)

    app.setWindowIcon(QIcon(str(resource_path("lavaStreamLogoNoText.png"))))

    # Overwriting this was not working the normal way
    pal = app.palette()
    pal.setColor(QPalette.Highlight, QColor("#D97452"))
    pal.setColor(QPalette.HighlightedText, QColor("#E9E9EA"))
    app.setPalette(pal)

    window = MainWindow()
    window.setWindowTitle("LavaStream")
    window.show()

    sys.exit(app.exec())

if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        from PySide6.QtWidgets import QApplication, QMessageBox
        app = QApplication.instance() or QApplication(sys.argv)
        QMessageBox.critical(None, "LavaStream - Error", str(e))
        sys.exit(1)