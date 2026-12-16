#!/usr/bin/env python3
#this belongs in apps/components/Media_Archival/depends/media_settings_func.py - Version: 3
# X-Seti - December16 2026 - Media Archival Workshop - Settings dialog

"""
Settings - encoding, scanning and transfer options. Themes: App Settings System.
"""

##class MediaSettingsMixin: -
# _browse
# _display_page
# _settings_field
# _settings_page
# _show_workshop_settings
# _update_transfer_info

from pathlib import Path

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QPalette
from PyQt6.QtWidgets import (QCheckBox, QComboBox, QDialog, QDialogButtonBox, QFileDialog, QFormLayout, QFrame,
                             QGroupBox, QHBoxLayout, QLabel, QLineEdit, QPushButton, QScrollArea, QSizePolicy,
                             QSpinBox,
                             QTabWidget, QVBoxLayout, QWidget)

from apps.app_info import App_name
from apps.methods.statusbar_func import add_statusbar_checkbox

# tab: {group: [(key, label, kind, help)]}; kind: text | file | folder | bool | (choices) | (min, max, unit)
_FIELDS = {
    "Encoding": {
        "HandBrake": [
            ("handbrake_command", "HandBrakeCLI", "file", "Name or full path of the HandBrake command line tool"),
            ("mp4_extension", "MP4 presets save as", (".m4v", ".mp4"), "File ending for MP4 presets"),
        ],
        "Checks and work files": [
            ("check_duration", "Compare lengths after encoding", "bool", "An encode that came out short is marked Failed"),
            ("work_dir", "Work folder", "folder", "Encodes are made here first. Empty: ~/.local/share/media_archival/work"),
        ],
    },
    "Scanning": {
        "Files to leave out": [
            ("minimum_size_mb", "Smaller than", (0, 102400, " MB"), "0 takes every size"),
            ("stable_seconds", "Changed in the last", (0, 86400, " seconds"), "They may still be copying"),
        ],
        "Drives": [
            ("drives_command", "Mount script", "file", "Run by Mount / Unmount Drives on the Library ribbon"),
        ],
    },
    "Transfer": {
        "Other machine (SSH)": [
            ("ssh_host", "Host", "text", "Name from ~/.ssh/config, or user@address"),
            ("ssh_port", "Port", (0, 65535, ""), "0 uses ~/.ssh/config"),
            ("ssh_key", "Key file", "file", "Empty uses ~/.ssh/config"),
        ],
        "Folders here": [
            ("export_dir", "Export", "folder", "Finished files here move to their import folder"),
            ("import_dir", "Import", "folder", "Files from their export folder arrive here"),
            ("transfer_stable_seconds", "Wait until unchanged for", (5, 86400, " seconds"), "Files still being written stay put"),
        ],
        "Folders on the other machine": [
            ("remote_export_dir", "Export", "text", "Inside their home folder"),
            ("remote_import_dir", "Import", "text", "Inside their home folder"),
        ],
    },
}


class MediaSettingsMixin: #vers 1
    """Workshop settings; the cog button opens App Settings System."""

    def _settings_field(self, kind, value) -> tuple: #vers 1
        """(widget, reader) for one setting."""
        if kind == "bool":
            widget = QCheckBox()
            widget.setChecked(value)
            return widget, widget.isChecked
        if isinstance(kind, tuple) and isinstance(kind[0], str):
            widget = QComboBox()
            widget.addItems(kind)
            widget.setCurrentText(value)
            return widget, widget.currentText
        if isinstance(kind, tuple):
            widget = QSpinBox()
            widget.setRange(kind[0], kind[1])
            widget.setSuffix(kind[2])
            widget.setValue(value)
            return widget, widget.value
        edit = QLineEdit(value)
        if kind == "text":
            return edit, lambda: edit.text().strip()

        def _browse(): #vers 1
            start = str(Path(edit.text() or "~").expanduser())
            if kind == "folder":
                path = QFileDialog.getExistingDirectory(edit, "Choose folder", start)
            else:
                path = QFileDialog.getOpenFileName(edit, "Choose file", start)[0]
            if path:
                edit.setText(path)
        row = QWidget()
        layout = QHBoxLayout(row)
        layout.setContentsMargins(0, 0, 0, 0)
        button = QPushButton("Browse...")
        button.clicked.connect(lambda _c=False: _browse())
        layout.addWidget(edit, 1)
        layout.addWidget(button)
        return row, lambda: edit.text().strip()

    def _settings_page(self, groups, readers) -> QWidget: #vers 1
        """One tab: grouped fields with their help below; scrolls when short."""
        page = QWidget()
        layout = QVBoxLayout(page)
        for title, fields in groups.items():
            box = QGroupBox(title)
            form = QFormLayout(box)
            form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.ExpandingFieldsGrow)
            for key, label, kind, text in fields:
                widget, readers[key] = self._settings_field(kind, self.config.get(key))
                widget.setToolTip(text)
                form.addRow(label + ":", widget)
                note = QLabel(text)
                note.setWordWrap(True)
                note.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
                note.setForegroundRole(QPalette.ColorRole.PlaceholderText)
                form.addRow("", note)
            layout.addWidget(box)
        layout.addStretch()
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setWidget(page)
        return scroll

    def _display_page(self) -> QWidget: #vers 1
        """Status bar, and the way to themes and fonts."""
        page = QWidget()
        layout = QVBoxLayout(page)
        add_statusbar_checkbox(self, layout)
        box = QGroupBox("Themes, colours and fonts")
        row = QHBoxLayout(box)
        button = QPushButton("Open App Settings...")
        button.clicked.connect(lambda _c=False: self._launch_theme_settings())
        row.addWidget(button)
        row.addStretch()
        layout.addWidget(box)
        layout.addStretch()
        return page

    def _show_workshop_settings(self, tab=""): #vers 2
        """Tabbed settings, saved on OK."""
        dialog = QDialog(self)
        dialog.setWindowTitle(f"{App_name} Settings")
        dialog.resize(640, 560)
        layout = QVBoxLayout(dialog)
        tabs, readers = QTabWidget(), {}
        for title, groups in _FIELDS.items():
            tabs.addTab(self._settings_page(groups, readers), title)
            if title == tab:
                tabs.setCurrentIndex(tabs.count() - 1)
        tabs.addTab(self._display_page(), "Display")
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
