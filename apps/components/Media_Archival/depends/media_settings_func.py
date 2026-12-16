#!/usr/bin/env python3
#this belongs in apps/components/Media_Archival/depends/media_settings_func.py - Version: 2
# X-Seti - December16 2026 - Media Archival Workshop - Settings dialog

"""
Settings - encoding, scanning and transfer options. Themes: App Settings System.
"""

##class MediaSettingsMixin: -
# _show_workshop_settings
# _update_transfer_info

from PyQt6.QtWidgets import (QCheckBox, QComboBox, QDialog, QDialogButtonBox, QFormLayout,
                             QLineEdit, QSpinBox, QTabWidget, QVBoxLayout, QWidget)

from apps.app_info import App_name
from apps.methods.statusbar_func import add_statusbar_checkbox

# tab: [(key, label, kind, hint)]
_FIELDS = {
    "Encoding": [
        ("handbrake_command", "HandBrakeCLI command", "text", "Name or full path"),
        ("mp4_extension", "MP4 presets save as", (".m4v", ".mp4"), "Extension for MP4 presets"),
        ("check_duration", "Check output length", "bool", "Fail an encode that came out short"),
        ("work_dir", "Work folder", "text", "Empty: ~/.local/share/media_archival/work"),
        ("drives_command", "Drives script", "text", "Run by Mount / Unmount Drives"),
    ],
    "Scanning": [
        ("minimum_size_mb", "Ignore files under (MB)", (0, 102400), "0 takes every size"),
        ("stable_seconds", "Unchanged for (seconds)", (0, 86400), "Leaves out files still being written"),
    ],
    "Transfer": [
        ("ssh_host", "SSH host", "text", "Alias from ~/.ssh/config, or user@address"),
        ("ssh_port", "Port", (0, 65535), "0: use ~/.ssh/config"),
        ("ssh_key", "Key file", "text", "Empty: use ~/.ssh/config"),
        ("export_dir", "Export folder here", "text", "Files here are moved to the other machine"),
        ("import_dir", "Import folder here", "text", "Files from the other machine arrive here"),
        ("remote_export_dir", "Their export folder", "text", "Relative to their home folder"),
        ("remote_import_dir", "Their import folder", "text", "Relative to their home folder"),
        ("transfer_stable_seconds", "Unchanged for (seconds)", (5, 86400), "Leaves out files still being written"),
    ],
}


class MediaSettingsMixin: #vers 1
    """Workshop settings; the cog button opens App Settings System."""

    def _show_workshop_settings(self, tab=""): #vers 1
        """Tabbed settings, saved on OK."""
        dialog = QDialog(self)
        dialog.setWindowTitle(f"{App_name} Settings")
        dialog.setMinimumWidth(560)
        layout = QVBoxLayout(dialog)
        tabs, readers = QTabWidget(), {}
        for title, fields in _FIELDS.items():
            page = QWidget()
            form = QFormLayout(page)
            for key, label, kind, hint in fields:
                value = self.config.get(key)
                if kind == "bool":
                    widget = QCheckBox()
                    widget.setChecked(value)
                    readers[key] = widget.isChecked
                elif kind == "text":
                    widget = QLineEdit(value)
                    widget.setPlaceholderText(hint)
                    readers[key] = lambda w=widget: w.text().strip()
                elif isinstance(kind[0], str):
                    widget = QComboBox()
                    widget.addItems(kind)
                    widget.setCurrentText(value)
                    readers[key] = widget.currentText
                else:
                    widget = QSpinBox()
                    widget.setRange(*kind)
                    widget.setValue(value)
                    readers[key] = widget.value
                widget.setToolTip(hint)
                form.addRow(label + ":", widget)
            tabs.addTab(page, title)
            if title == tab:
                tabs.setCurrentWidget(page)
        display = QWidget()
        display_layout = QVBoxLayout(display)
        add_statusbar_checkbox(self, display_layout)
        display_layout.addStretch()
        tabs.addTab(display, "Display")
        layout.addWidget(tabs)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(dialog.accept)
        buttons.rejected.connect(dialog.reject)
        layout.addWidget(buttons)
        if dialog.exec():
            old_cli = self.config.get("handbrake_command")
            self.config.set(**{key: read() for key, read in readers.items()})
            self._update_transfer_info()
            if self.config.get("handbrake_command") != old_cli and not self.tools_thread.isRunning():
                self._load_tools()

    def _update_transfer_info(self): #vers 1
        """Plain summary at the top of the Transfer tab."""
        c = self.config
        if c.get("ssh_host"):
            text = (f"Moves finished files: {c.get('export_dir')} to {c.get('ssh_host')}:{c.get('remote_import_dir')}, "
                    f"and {c.get('ssh_host')}:{c.get('remote_export_dir')} to {c.get('import_dir')}.")
        else:
            text = "No SSH host set. Press Setup to add one."
        self.transfer_info.setText(text)
