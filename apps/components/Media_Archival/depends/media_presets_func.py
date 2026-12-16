#!/usr/bin/env python3
#this belongs in apps/components/Media_Archival/depends/media_presets_func.py - Version: 2
# X-Seti - December16 2026 - Media Archival Workshop - Preset import / export

"""
Preset import / export - Encode ribbon buttons and their dialogs.
"""

##class MediaPresetsMixin: -
# _export_presets
# _fill_presets
# _import_preset_files
# _import_presets
# _pick_presets
# _preset_folders
# _reload_user_presets
# _set_size
# _update_size_buttons

from pathlib import Path

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QCursor
from PyQt6.QtWidgets import (QDialog, QDialogButtonBox, QFileDialog, QHBoxLayout, QListWidget, QListWidgetItem,
                             QMenu, QMessageBox, QPushButton, QVBoxLayout)

from apps.core import media_presets as mp

BUNDLED_DIR = Path(__file__).resolve().parents[4] / "presets"


class MediaPresetsMixin: #vers 1
    """Keeps user_presets and the preset list in step."""

    def _preset_folders(self) -> tuple: #vers 1
        """Presets in the repo, then imported ones."""
        return BUNDLED_DIR, self.data_dir / "presets"

    def _reload_user_presets(self): #vers 1
        """Update in place; a running queue sees new presets."""
        self.user_presets.update(mp.load_user_presets(*self._preset_folders()))

    def _fill_presets(self, select=""): #vers 2
        """Preset list: yours first, then HandBrake's."""
        combo = self.preset_combo
        wanted = select or combo.currentText() or self.config.get("preset")
        combo.blockSignals(True)
        combo.clear()
        combo.addItems([*sorted(self.user_presets, key=mp.sort_key), *(p for p in self._builtin_presets if p not in self.user_presets)])
        combo.setCurrentIndex(max(0, combo.findText(wanted)))
        combo.blockSignals(False)
        self._update_size_buttons()

    def _set_size(self, size): #vers 1
        """Switch to the same preset at another size."""
        index = self.preset_combo.findText(mp.sibling_name(self.preset_combo.currentText(), size))
        if index >= 0:
            self.preset_combo.setCurrentIndex(index)
        self._update_size_buttons()

    def _update_size_buttons(self): #vers 1
        """Tick the current size; sizes without a matching preset are off."""
        current = self.preset_combo.currentText()
        for size, act in self._size_acts.items():
            name = mp.sibling_name(current, size)
            act.setChecked(bool(name) and name == current)
            act.setEnabled(bool(name) and self.preset_combo.findText(name) >= 0)

    def _import_presets(self): #vers 1
        """Files, or HandBrake's own collection when found."""
        own = mp.find_handbrake_presets()
        if own is None:
            self._import_preset_files()
            return
        menu = QMenu(self)
        menu.addAction("Preset files...", self._import_preset_files)
        menu.addAction("All my presets from HandBrake", lambda: self._import_preset_files([str(own)]))
        menu.exec(QCursor.pos())

    def _import_preset_files(self, paths=None): #vers 1
        """Read files, ask once about clashes, save."""
        if not paths:
            paths, _filter = QFileDialog.getOpenFileNames(self, "Import HandBrake presets", str(Path.home()),
                                                          "HandBrake presets (*.json)")
        items, problems = [], []
        for path in paths:
            try:
                found = mp.read_preset_file(path)
            except (OSError, ValueError) as e:
                problems.append(f"{Path(path).name}: {e}")
                continue
            if not found:
                problems.append(f"{Path(path).name}: no presets of yours in this file")
            items += [(name, doc, Path(path).stem) for name, doc in found]
        for problem in problems:
            self._log(f"Preset import: {problem}")
        if not items:
            if paths:
                self._set_status("No presets imported - see the Log tab")
            return
        choice, clashes = "both", mp.find_clashes(items, self.user_presets)
        if clashes:
            box = QMessageBox(QMessageBox.Icon.Question, "Import presets",
                              f"{len(clashes)} preset name(s) are used by different presets:\n\n"
                              + "\n".join(clashes[:10]) + ("\n..." if len(clashes) > 10 else ""), parent=self)
            buttons = {box.addButton("Keep both", QMessageBox.ButtonRole.AcceptRole): "both",
                       box.addButton("Replace", QMessageBox.ButtonRole.DestructiveRole): "replace",
                       box.addButton("Skip these", QMessageBox.ButtonRole.ActionRole): "skip"}
            box.addButton(QMessageBox.StandardButton.Cancel)
            box.exec()
            choice = buttons.get(box.clickedButton())
            if choice is None:
                return
        try:
            added = mp.save_imported(items, self.user_presets, self._preset_folders()[1], choice)
        except OSError as e:
            self._set_status(f"Preset import failed: {e}")
            return
        self._reload_user_presets()
        self._fill_presets(select=next(iter(added), ""))
        self._encode_choice_changed()
        text = f"{len(added)} presets imported, {len(items) - len(added)} already here or skipped"
        self._set_status(text + (f", {len(problems)} file(s) not read" if problems else ""))
        self._log(text + (": " + ", ".join(added) if added else ""))

    def _pick_presets(self) -> list: #vers 1
        """Tick list of your presets; [] when cancelled."""
        dialog = QDialog(self)
        dialog.setWindowTitle("Export presets")
        dialog.resize(460, 420)
        layout = QVBoxLayout(dialog)
        names = QListWidget()
        names.setAlternatingRowColors(True)
        for name in sorted(self.user_presets, key=mp.sort_key):
            item = QListWidgetItem(name)
            item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            item.setCheckState(Qt.CheckState.Checked)
            names.addItem(item)
        layout.addWidget(names)
        rows = [names.item(i) for i in range(names.count())]
        row = QHBoxLayout()
        for text, state in (("Tick all", Qt.CheckState.Checked), ("Untick all", Qt.CheckState.Unchecked)):
            button = QPushButton(text)
            button.clicked.connect(lambda _c=False, s=state: [item.setCheckState(s) for item in rows])
            row.addWidget(button)
        row.addStretch()
        layout.addLayout(row)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(dialog.accept)
        buttons.rejected.connect(dialog.reject)
        layout.addWidget(buttons)
        if not dialog.exec():
            return []
        return [item.text() for item in rows if item.checkState() == Qt.CheckState.Checked]

    def _export_presets(self): #vers 1
        """Chosen presets into a file HandBrake can import."""
        if not self.user_presets:
            self._set_status("No presets of your own to export")
            return
        names = self._pick_presets()
        if not names:
            return
        path, _filter = QFileDialog.getSaveFileName(self, "Export HandBrake presets",
                                                    str(Path.home() / "handbrake-presets.json"),
                                                    "HandBrake presets (*.json)")
        if not path:
            return
        path = path if path.lower().endswith(".json") else path + ".json"
        try:
            written = mp.export_presets([self.user_presets[n] for n in names], path)
        except OSError as e:
            self._set_status(f"Export failed: {e}")
            return
        self._set_status(f"{len(names)} presets exported to " + ", ".join(p.name for p in written))
        self._log(f"Exported {len(names)} presets: " + ", ".join(str(p) for p in written))
