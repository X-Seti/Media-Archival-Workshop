#!/usr/bin/env python3
#this belongs in apps/components/Media_Archival/depends/media_list_func.py - Version: 2
# X-Seti - December16 2026 - Media Archival Workshop - Lists

"""
Lists - locations, media table, thumbnails and frame preview.
"""

##Methods list -
# human_size

##class _SortItem: -
# __lt__

##class MediaListMixin: -
# _add_location
# _filter_rows
# _fill_row
# _frame_ready
# _location_toggled
# _media_menu
# _queue_thumbs
# _refresh_locations
# _refresh_media
# _refresh_row
# _remove_location
# _remove_selected
# _request_preview
# _selected_paths
# _selection_changed
# _set_view
# _step_position
# _thumb_ready
# _toggle_media_view
# _update_counts

from pathlib import Path

from PyQt6.QtCore import Qt, QUrl
from PyQt6.QtGui import QDesktopServices, QIcon, QPixmap
from PyQt6.QtWidgets import QFileDialog, QListWidgetItem, QMenu, QTableWidgetItem

PATH = Qt.ItemDataRole.UserRole
SORT = Qt.ItemDataRole.UserRole + 1
STATUS_TEXT = {"NEW": "New", "QUEUED": "Queued", "ENCODING": "Encoding", "COPYING": "Copying",
               "DONE": "Done", "SKIPPED": "Skipped", "FAILED": "Failed", "COPY_FAILED": "Copy failed"}
STATUS_FILTER = {"New": {"NEW"}, "Queued": {"QUEUED", "ENCODING", "COPYING"}, "Done": {"DONE"},
                 "Problems": {"FAILED", "COPY_FAILED", "SKIPPED"}}


def human_size(size) -> str: #vers 1
    """Bytes as MB or GB."""
    if not size:
        return ""
    return f"{size / 1024 ** 3:.2f} GB" if size >= 1024 ** 3 else f"{size / 1024 ** 2:.1f} MB"


class _SortItem(QTableWidgetItem): #vers 1
    """Sorts by number when it has one."""

    def __lt__(self, other): #vers 1
        a, b = self.data(SORT), other.data(SORT)
        if a is not None and b is not None:
            return a < b
        return self.text().lower() < other.text().lower()


class MediaListMixin: #vers 1
    """Locations dock, media tables and viewport feeding."""

    # - Locations

    def _refresh_locations(self): #vers 1
        """Rebuild the list; offline folders are marked."""
        self.location_list.blockSignals(True)
        self.location_list.clear()
        for loc in self.config.get("locations"):
            online = Path(loc["path"]).expanduser().is_dir()
            item = QListWidgetItem(loc["path"] + ("" if online else "   (offline)"))
            item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            item.setCheckState(Qt.CheckState.Checked if loc["enabled"] else Qt.CheckState.Unchecked)
            item.setToolTip("Ticked folders are scanned, with their sub-folders")
            self.location_list.addItem(item)
        self.location_list.blockSignals(False)

    def _add_location(self): #vers 1
        start = Path.home() / "purplepi"
        path = QFileDialog.getExistingDirectory(self, "Add location",
                                                str(start if start.is_dir() else Path.home()))
        if not path:
            return
        locations = self.config.get("locations")
        if path not in [loc["path"] for loc in locations]:
            locations.append({"name": Path(path).name or path, "path": path, "enabled": True, "recursive": True})
            self.config.set(locations=locations)
        self._refresh_locations()

    def _remove_location(self): #vers 1
        """Forget the selected folder."""
        row = self.location_list.currentRow()
        if row >= 0:
            locations = self.config.get("locations")
            del locations[row]
            self.config.set(locations=locations)
            self._refresh_locations()

    def _location_toggled(self, item): #vers 1
        locations = self.config.get("locations")
        locations[self.location_list.row(item)]["enabled"] = item.checkState() == Qt.CheckState.Checked
        self.config.set(locations=locations)

    # - Media tables

    def _refresh_media(self): #vers 1
        """Reload both tables, keeping the selection."""
        selected = set(self._selected_paths())
        rows = self.db.rows()
        self._row_items = {}
        for table in (self.media_table, self.thumb_table):
            table.blockSignals(True)
            table.setSortingEnabled(False)
            table.clearSelection()
            table.setRowCount(len(rows))
        for index, row in enumerate(rows):
            self._fill_row(index, row)
        self.media_table.setSortingEnabled(True)
        for table in (self.media_table, self.thumb_table):
            table.blockSignals(False)
        for path in selected & self._row_items.keys():
            for item in self._row_items[path]["items"]:
                item.setSelected(True)
        self._filter_rows()
        self._update_counts()

    def _fill_row(self, index, row): #vers 1
        """Create the items for one file."""
        path = row["path"]
        items = [_SortItem() for _ in range(7)]
        for column, item in enumerate(items):
            item.setData(PATH, path)
            self.media_table.setItem(index, column, item)
        thumb, details = QTableWidgetItem(), QTableWidgetItem()
        for column, item in enumerate((thumb, details)):
            item.setData(PATH, path)
            self.thumb_table.setItem(index, column, item)
        self.thumb_table.setRowHeight(index, 70)
        if path in self._thumbs:
            thumb.setIcon(self._thumbs[path])
        self._row_items[path] = {"items": items, "thumb": thumb, "details": details, "row": None}
        self._refresh_row(row)

    def _refresh_row(self, row): #vers 1
        """Update one file's texts in both tables."""
        entry = self._row_items.get(row["path"])
        if entry is None:
            return
        entry["row"] = row
        path, size, out = Path(row["path"]), row["size"], row["output_size"]
        saved = 100 - out * 100 / size if out and size else None
        how = row["preset"] or ""
        if row["mode"] == "av1":
            how = f"{row['encoder']} Q{row['quality']:g}, {how}"
        status = STATUS_TEXT[row["status"]]
        texts = [path.name, status, human_size(size), human_size(out),
                 "" if saved is None else f"{saved:.0f}%", how, str(path.parent)]
        for item, text, number in zip(entry["items"], texts,
                                      (None, None, size, out or 0, -1e9 if saved is None else saved, None, None)):
            item.setText(text)
            item.setData(SORT, number)
            item.setToolTip(row["error"] or str(path))
        entry["details"].setText(f"{path.name}\n{status}   {human_size(size)}"
                                 + (f" to {human_size(out)} ({saved:.0f}% saved)" if saved is not None else ""))
        entry["details"].setToolTip(row["error"] or str(path))

    def _filter_rows(self, *_args): #vers 1
        """Apply search text and status filter to both tables."""
        text = self.search_box.text().lower()
        wanted = STATUS_FILTER.get(self.filter_combo.currentText())
        for entry in self._row_items.values():
            row = entry["row"]
            hide = text not in row["path"].lower() or (wanted is not None and row["status"] not in wanted)
            self.media_table.setRowHidden(entry["items"][0].row(), hide)
            self.thumb_table.setRowHidden(entry["thumb"].row(), hide)
        self._queue_thumbs()

    def _update_counts(self): #vers 1
        counts = self.db.counts()
        self.count_label.setText("   ".join(f"{STATUS_TEXT[s]}: {counts[s]}" for s in STATUS_TEXT if s in counts))

    def _selected_paths(self) -> list: #vers 1
        """Visible selected files, in table order."""
        table = self.media_stack.currentWidget()
        return [table.item(i.row(), 0).data(PATH) for i in sorted(table.selectionModel().selectedRows())
                if not table.isRowHidden(i.row())]

    def _toggle_media_view(self): #vers 1
        """Details table or thumbnails; selection follows."""
        selected = self._selected_paths()
        self.media_stack.setCurrentIndex(1 - self.media_stack.currentIndex())
        table = self.media_stack.currentWidget()
        table.clearSelection()
        for path in selected:
            entry = self._row_items[path]
            for item in (entry["items"] if table is self.media_table else (entry["thumb"], entry["details"])):
                item.setSelected(True)
        self._queue_thumbs()

    def _media_menu(self, pos): #vers 1
        """Right-click on a file."""
        paths = self._selected_paths()
        if not paths:
            return
        menu = QMenu(self)
        menu.addAction("Queue", self._queue_selected)
        menu.addAction("Remove from list", self._remove_selected)
        menu.addSeparator()
        menu.addAction("Play source", lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(paths[0])))
        out = self.db.get(paths[0])["output_path"]
        if out and Path(out).exists():
            menu.addAction("Play output", lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(out)))
        menu.addAction("Open folder",
                       lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(str(Path(paths[0]).parent))))
        menu.exec(self.media_stack.currentWidget().viewport().mapToGlobal(pos))

    def _remove_selected(self): #vers 1
        """Forget files; nothing on disk is deleted."""
        for path in self._selected_paths():
            self.db.remove(path)
        self._refresh_media()

    # - Thumbnails and preview

    def _queue_thumbs(self, *_args): #vers 1
        """Ask for thumbnails of the rows on screen."""
        if self.media_stack.currentWidget() is not self.thumb_table:
            return
        table, wanted = self.thumb_table, []
        first, last = table.rowAt(0), table.rowAt(table.viewport().height() - 1)
        for row in range(max(0, first), (last if last >= 0 else table.rowCount() - 1) + 1):
            path = table.item(row, 0).data(PATH)
            if not table.isRowHidden(row) and path not in self._thumbs:
                wanted.append(path)
        self.frame_thread.request_thumbs(wanted)

    def _thumb_ready(self, path, image): #vers 1
        self._thumbs[path] = QIcon(QPixmap.fromImage(image)) if not image.isNull() else QIcon()
        if path in self._row_items:
            self._row_items[path]["thumb"].setIcon(self._thumbs[path])

    def _selection_changed(self): #vers 1
        """Preview the first selected file after a short pause."""
        self.preview_widget.clear("Loading..." if self._selected_paths() else "No file selected")
        self.info_label.setText(" ")
        self._preview_timer.start()

    def _request_preview(self): #vers 1
        paths = self._selected_paths()
        if not paths:
            return
        row = self.db.get(paths[0])
        out = row["output_path"] if row["status"] == "DONE" else ""
        self._preview_path, self._preview_info = paths[0], {}
        self.frame_thread.request(paths[0], out or "", self.position_slider.value() / 1000)

    def _frame_ready(self, path, kind, image, info): #vers 1
        """Show a frame if its file is still selected."""
        if path != self._preview_path or path not in self._selected_paths():
            return
        if kind == "source" and image.isNull():
            self.preview_widget.message = "Cannot read this file - is the drive mounted?"
        self.preview_widget.set_frame(kind, None if image.isNull() else image)
        if info.get("codec"):
            minutes, seconds = divmod(int(info["duration"]), 60)
            self._preview_info[kind] = (f"{kind.capitalize()}: {info['codec']} {info['width']}x{info['height']}, "
                                        f"{minutes}:{seconds:02d}, {info['audio']} audio, {human_size(info['size'])}")
        error = self.db.get(path)["error"]
        self.info_label.setText("\n".join([*self._preview_info.values(), *([error] if error else [])]) or " ")

    def _set_view(self, view): #vers 1
        """Source, compare or output."""
        for name, act in self._view_acts.items():
            act.setChecked(name == view)
        self.preview_widget.set_view(view)

    def _step_position(self, step): #vers 1
        self.position_slider.setValue(self.position_slider.value() + step)
