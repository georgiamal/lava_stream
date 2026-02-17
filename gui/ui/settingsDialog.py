from typing import TYPE_CHECKING

from PySide6.QtWidgets import (
    QLineEdit, QLabel, QPushButton, QHBoxLayout, QVBoxLayout, 
    QSizePolicy, QComboBox, QDialog, QMessageBox
)
from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QDoubleValidator, QIntValidator

from .baseDialog import BaseDialog
from .presetNameDialog import PresetNameDialog
from ..settings.schema import FIELD_DEFS

if TYPE_CHECKING:
    from ..settings.store import SettingsStore

class SettingsDialog(BaseDialog):
    settings_saved = Signal(dict)

    def __init__(self, parent=None, initial_values: dict | None = None):
        super().__init__("Analysis Settings", parent, obj_name="SettingsDialog")
        
        self._store: "SettingsStore | None" = None
        self._presets_snapshot: dict[str, dict[str, str]] = {}
        self._values: dict[str, str] | None = None

        initial_values = initial_values or {}
        self._initial_values = dict(initial_values)

        self.content_layout.setContentsMargins(16, 20, 16, 20)
        self.content_layout.setSpacing(12)

        # --- Preset row ---
        presets_row = QHBoxLayout()
        presets_row.setSpacing(8)

        presets_label = QLabel("Preset:", self)
        presets_label.setObjectName("SettingsDialogLabel")
        presets_label.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Preferred)

        self.preset_combo = QComboBox(self)
        self.preset_combo.setObjectName("SettingsDialogPresetCombo")
        self.preset_combo.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.preset_combo.currentIndexChanged.connect(self._on_preset_selected)
        self.preset_combo.setCursor(Qt.PointingHandCursor)

        view = self.preset_combo.view()
        view.setCursor(Qt.PointingHandCursor)
        view.setMouseTracking(True)

        presets_row.addWidget(presets_label)
        presets_row.addWidget(self.preset_combo)

        self.content_layout.addLayout(presets_row)

        # --- Form ---  
        form = QVBoxLayout()
        form.setSpacing(10)

        def make_row(field):
            key = field["key"]
            row = QHBoxLayout()
            row.setSpacing(12)

            label = QLabel(field["label"], self)
            label.setObjectName("SettingsDialogLabel")
            label.setToolTip(field["tooltip"])
            label.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Preferred)

            edit = QLineEdit(self)
            edit.setObjectName("SettingsDialogInput")
            edit.setText(str(self._initial_values.get(key, "")))

            if "placeholder" in field:
                edit.setPlaceholderText(field["placeholder"])
                
            if field.get("type") == "float":
                min_val = field.get("min", 0.0)
                max_val = field.get("max", 9999.0)
                decimals = field.get("decimals", 2)
                validator = QDoubleValidator(min_val, max_val, decimals)
                validator.setNotation(QDoubleValidator.StandardNotation)
                edit.setValidator(validator)

            row.addWidget(label)
            row.addWidget(edit)
            return row, edit
        
        rows: dict[str, QLineEdit] = {}
        for field in FIELD_DEFS:
            row, edit = make_row(field)
            rows[field["key"]] = edit
            form.addLayout(row)

        self._inputs = rows

        self.content_layout.addSpacing(20)
        self.content_layout.addLayout(form)
        self.content_layout.addSpacing(20)

        # --- Buttons at the buttom ---
        btn_row = QHBoxLayout()

        self.save_preset_btn = QPushButton("Save as preset…", self)
        self.save_preset_btn.setObjectName("SettingsDialogSavePreset")
        self.save_preset_btn.clicked.connect(self._on_save_preset)
        self.save_preset_btn.setCursor(Qt.PointingHandCursor)

        btn_row.addWidget(self.save_preset_btn)
        btn_row.addStretch(1)
        
        cancel_btn = QPushButton("Cancel", self)
        cancel_btn.setObjectName("SettingsDialogCancel")
        cancel_btn.clicked.connect(self.reject)
        cancel_btn.setCursor(Qt.PointingHandCursor)

        apply_btn = QPushButton("Apply", self)
        apply_btn.setObjectName("SettingsDialogApply")
        apply_btn.clicked.connect(self._on_apply)
        apply_btn.setCursor(Qt.PointingHandCursor)

        btn_row.addWidget(cancel_btn)
        btn_row.addWidget(apply_btn)

        self.content_layout.addLayout(btn_row)

    def _validate_required_fields(self) -> bool:
        """Retrun false if any field is empty."""
        empty_labels: list[str] = []

        for field in FIELD_DEFS:
            key = field["key"]
            widget = self._inputs[key]
            if not widget.text().strip():
                empty_labels.append(field["label"])

        if empty_labels:
            QMessageBox.warning(
                self,
                "Missing values",
                "Please fill in all fields before continuing. \n\n"
                "Empty fields:\n- " + "\n- ".join(empty_labels),
            )

            first_key = FIELD_DEFS[0]["key"]
            for field in FIELD_DEFS:
                if field["label"] in empty_labels:
                    first_key = field["key"]
                    break
            
            self._inputs[first_key].setFocus()
            return False
            
        return True

    def _populate_preset_combo(self) -> None:
        """Fill the preset dropdown"""
        self.preset_combo.blockSignals(True)
        self.preset_combo.clear()

        self.preset_combo.addItem("Select preset...", userData=None)

        names = sorted(self._presets_snapshot.keys())
        for name in names:
            self.preset_combo.addItem(name, userData=name)

        self.preset_combo.blockSignals(False)

    def _collect_values(self) -> dict[str, str]:
        return {k: w.text() for k, w in self._inputs.items()}
    
    def _on_preset_selected(self, index: int) -> None:
        """When a preset setting has been chosen"""
        if self._store is None:
            return
        
        preset_name = self.preset_combo.itemData(index)

        if not preset_name:
            for widget in self._inputs.values():
                widget.clear()
            return
        
        values = self._store.get_preset(preset_name) or {}

        for key, widget  in self._inputs.items():
            widget.setText(values.get(key, ""))

    def _on_save_preset(self) -> None:
        """Save the preset settings"""
        if self._store is None:
            return 
        
        if not self._validate_required_fields():
            return

        hint_name = ""
        current_index = self.preset_combo.currentIndex()
        current_data = self.preset_combo.itemData(current_index)
        if isinstance(current_data, str):
            hint_name = current_data

        dlg = PresetNameDialog(parent=self, initial_name=hint_name)
        if dlg.exec() != QDialog.Accepted:
            return

        name = dlg.preset_name()
        if not name:
            return
        
        name = name.strip()
        if not name:
            return
        
        if name in self._presets_snapshot:
            reply = QMessageBox.question(
                self,
                "Overwrite preset?",
                f'A preset named "{name}" already exists.\nDo you want to overwrite it?',
                QMessageBox.Yes | QMessageBox.No,
                QMessageBox.No
            )
            if reply != QMessageBox.Yes:
                return

        values = self._collect_values()
        self._store.upsert_preset(name, values)

        self._presets_snapshot = self._store.all_presets()
        self._populate_preset_combo()

        index = self.preset_combo.findData(name)
        if index >= 0:
            self.preset_combo.setCurrentIndex(index)
    
    def _on_apply(self):
        if not self._validate_required_fields():
            return

        self._values = self._collect_values()
        self.settings_saved.emit(self._values)
        self.accept()

    def _values_match_preset(self, preset_values: dict[str, str], current_values: dict[str, str]) -> bool:
        """Check if keys match preset and current values"""
        for field in FIELD_DEFS:
            key = field["key"]
            if str(preset_values.get(key, "")) != str(current_values.get(key, "")):
                return False
        return True
    
    def _select_matching_preset_if_any(self) -> None:
        """If initial values match a named preset, select the preset in the combo"""
        if not self._initial_values:
            return

        for name, preset_values in self._presets_snapshot.items():
            if self._values_match_preset(preset_values, self._initial_values):
                idx = self.preset_combo.findData(name)
                if idx >= 0:
                    self.preset_combo.setCurrentIndex(idx)
                break

    def values(self) -> dict | None:
        return self._values
    
    def set_store(self, store: "SettingsStore") -> None:
        """Attach a SettingsStore and populate preset combo"""
        self._store = store
        self._presets_snapshot = store.all_presets()
        self._populate_preset_combo()

        self._select_matching_preset_if_any()
