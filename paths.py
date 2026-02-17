from pathlib import Path
import sys

if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
    BASE_DIR = Path(sys._MEIPASS)
else:
    BASE_DIR = Path(__file__).resolve().parent

GUI_DIR = BASE_DIR / "gui"
RESOURCES_DIR = GUI_DIR / "resources"
BUNDLED_SETTINGS_DIR = GUI_DIR / "settings"

USER_SETTINGS_DIR = (
    Path.home() / ".lavastream" / "settings"
)
USER_SETTINGS_DIR.mkdir(parents=True, exist_ok=True)

def resource_path(*parts) -> Path:
    return RESOURCES_DIR / Path(*parts)