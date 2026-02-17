import csv
from typing import Dict, List

from paths import USER_SETTINGS_DIR
from .schema import SETTINGS_FIELD_KEYS, CSV_FIELDNAMES


class SettingsStore:
    def __init__(self):
        self.path = USER_SETTINGS_DIR / "analysis_presets.csv"
        self._presets: Dict[str, Dict[str, str]] = {}

    def load(self) -> None:
        self._presets.clear()
        if not self.path.exists():
            return
        
        with self.path.open("r", newline="", encoding="utf-8") as file:
            reader = csv.DictReader(file)
            for row in reader:
                name = row.get("name")
                if not name:
                    continue

                self._presets[name] = {
                    key: row.get(key, "")
                    for key in SETTINGS_FIELD_KEYS
                }

    def save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)

        with self.path.open("w", newline="", encoding="utf-8") as file:
            writer = csv.DictWriter(file, fieldnames=CSV_FIELDNAMES)
            writer.writeheader()

            for name, values in self._presets.items():
                row = {"name": name}
                row.update(values)
                writer.writerow(row)

    def upsert_preset(self, name: str, values: Dict[str, str]) -> None:
        self._presets[name] = {
            k: values.get(k, "") for k in SETTINGS_FIELD_KEYS
        }
        self.save()

    def delete_preset(self, name: str) -> None:
        if name in self._presets:
            del self._presets[name]
            self.save()

    def list_names(self) -> List[str]:
        return sorted(self._presets.keys())

    def get_preset(self, name: str) -> Dict[str, str] | None:
        return self._presets.get(name)

    def all_presets(self) -> Dict[str, Dict[str, str]]:
        return dict(self._presets)
