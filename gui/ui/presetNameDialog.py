from PySide6.QtWidgets import (
    QLineEdit, QLabel, QPushButton, QHBoxLayout, QVBoxLayout, QSizePolicy
)
from PySide6.QtCore import Qt, Signal
from .baseDialog import BaseDialog

class PresetNameDialog(BaseDialog):
    name_accepted = Signal(str)

    def __init__(self, parent=None, initial_name: str = ""):
        super().__init__("Save preset", parent, obj_name="SettingsDialog")

        self._name: str | None = None

        self.content_layout.setContentsMargins(16, 20, 16, 20)
        self.content_layout.setSpacing(12)

        label = QLabel("Preset name: ", self)
        label.setObjectName("SettingsDialogLabel")

        self.edit = QLineEdit(self)
        self.edit.setObjectName("SettingsDialogInput")
        self.edit.setText(initial_name)
        self.edit.setPlaceholderText("Enter a name for this preset...")

        row = QVBoxLayout()
        row.setSpacing(6)
        row.addWidget(label)
        row.addWidget(self.edit)

        self.content_layout.addLayout(row)
        self.content_layout.addSpacing(16)

        btn_row = QHBoxLayout()
        btn_row.addStretch(1)

        cancel_btn = QPushButton("Cancel", self)
        cancel_btn.setObjectName("SettingsDialogCancel")
        cancel_btn.clicked.connect(self.reject)

        save_btn = QPushButton("Save", self)
        save_btn.setObjectName("SettingsDialogApply")
        save_btn.clicked.connect(self._on_save)

        btn_row.addWidget(cancel_btn)
        btn_row.addWidget(save_btn)

        self.content_layout.addLayout(btn_row)

        self.edit.setFocus()
        self.edit.selectAll()

    def _on_save(self):
        text = self.edit.text().strip()
        if not text:
            return
        
        self._name = text
        self.name_accepted.emit(text)
        self.accept()

    def preset_name(self) -> str | None:
        return self._name