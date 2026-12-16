#!/usr/bin/env python3
#this belongs in apps/components/Media_Archival/depends/media_core_logic_func.py - Version: 2
# X-Seti - December16 2026 - Media Archival Workshop - Queue and transfer logic

"""
Core logic - scan, encode queue, drive mounts and SSH transfer.
"""

##class MediaCoreLogicMixin: -
# _auto_transfer_toggled
# _encode_choice
# _encode_choice_changed
# _job_done
# _job_progress
# _job_running
# _load_tools
# _queue_all_new
# _queue_failed
# _queue_finished
# _queue_paths
# _queue_selected
# _scan
# _scan_done
# _scan_failed
# _start_queue
# _start_transfer
# _stop_queue
# _stop_threads
# _test_transfer
# _toggle_drives
# _tools_ready
# _transfer_done
# _transfer_now
# _update_actions
# _work_dir

import subprocess
from pathlib import Path

from PyQt6.QtCore import QTimer

from apps.components.Media_Archival.depends.media_list_func import STATUS_TEXT
from apps.components.Media_Archival.depends.media_workers import (
    JobThread, ScanThread, ToolsThread, TransferThread)
from apps.core.media_encoder import AV1_HARDWARE, load_user_presets

PRESET_DIR = Path(__file__).resolve().parents[4] / "presets"


class MediaCoreLogicMixin: #vers 1
    """Starts the worker threads and shows their results."""

    # - HandBrake presets and encoders

    def _load_tools(self): #vers 1
        """Look up presets and AV1 encoders in the background."""
        self._tools_ok = False
        try:
            self.user_presets = load_user_presets(PRESET_DIR)
        except (OSError, ValueError) as e:
            self.user_presets = {}
            self._log(f"Cannot read presets folder: {e}")
        self.tools_thread = ToolsThread(self.config.get("handbrake_command"), self)
        self.tools_thread.ready.connect(self._tools_ready)
        self.tools_thread.start()
        self._update_actions()

    def _tools_ready(self, builtin, encoders, problem): #vers 1
        """Fill the Encode ribbon."""
        self._tools_ok = not problem
        if problem:
            self._set_status(problem)
            self._log(problem)
        for combo in (self.mode_combo, self.preset_combo, self.av1_combo, self.quality_spin):
            combo.blockSignals(True)
        self.preset_combo.clear()
        self.preset_combo.addItems([*self.user_presets, *(p for p in builtin if p not in self.user_presets)])
        self.preset_combo.setCurrentIndex(max(0, self.preset_combo.findText(self.config.get("preset"))))
        self.av1_combo.clear()
        for name in encoders:
            self.av1_combo.addItem(AV1_HARDWARE[name][0], name)
        self.av1_combo.setCurrentIndex(max(0, self.av1_combo.findData(self.config.get("av1_encoder"))))
        self.mode_combo.model().item(1).setEnabled(bool(encoders))
        mode = self.config.get("encode_mode") if encoders else "preset"
        self.mode_combo.setCurrentIndex(self.mode_combo.findData(mode))
        self.quality_spin.setValue(int(self.config.get("av1_quality")))
        for combo in (self.mode_combo, self.preset_combo, self.av1_combo, self.quality_spin):
            combo.blockSignals(False)
        if not encoders and not problem:
            self._log("No hardware AV1 encoder found by HandBrakeCLI; AV1 is off")
        self._update_actions()

    def _encode_choice(self) -> tuple: #vers 1
        """(mode, preset, encoder, quality) for new jobs."""
        return (self.mode_combo.currentData(), self.preset_combo.currentText(),
                self.av1_combo.currentData() or "", self.quality_spin.value())

    def _encode_choice_changed(self, *_args): #vers 1
        mode, preset, encoder, quality = self._encode_choice()
        self.config.set(encode_mode=mode, preset=preset, av1_quality=quality,
                        **({"av1_encoder": encoder} if encoder else {}))
        self._update_actions()

    def _update_actions(self): #vers 1
        """Enable only what can run now."""
        running, av1 = self._job_running(), self.mode_combo.currentData() == "av1"
        self.av1_combo.setEnabled(av1)
        self.quality_spin.setEnabled(av1)
        for widget in (self.queue_act, self.queue_new_act):
            widget.setEnabled(self._tools_ok)
        for widget in (self.start_act, self.start_btn):
            widget.setEnabled(self._tools_ok and not running)
        for widget in (self.stop_act, self.stop_btn):
            widget.setEnabled(running)
        scanning = self.scan_thread is not None and self.scan_thread.isRunning()
        for widget in (self.scan_act, self.scan_btn):
            widget.setEnabled(not scanning)

    # - Scan

    def _scan(self): #vers 1
        """Scan ticked locations in the background."""
        if self.scan_thread is not None and self.scan_thread.isRunning():
            return
        self._refresh_locations()
        locations = self.config.get("locations")
        if not locations:
            self._set_status("Add a location first")
            return
        self._set_status("Scanning...")
        self.scan_thread = ScanThread(self.db_path, locations, self.config.get("minimum_size_mb") * 1024 * 1024,
                                      self.config.get("stable_seconds"), self)
        self.scan_thread.done.connect(self._scan_done)
        self.scan_thread.failed.connect(self._scan_failed)
        self.scan_thread.finished.connect(self._update_actions)
        self.scan_thread.start()
        self._update_actions()

    def _scan_done(self, result): #vers 1
        text = (f"{result['found']} videos, {result['new']} new or changed; left out: {result['small']} small, "
                f"{result['busy']} still changing, {result['outputs']} made here")
        if result["offline"]:
            text += "; offline: " + ", ".join(result["offline"])
        self._set_status(text)
        self._log("Scan: " + text)
        self._refresh_media()

    def _scan_failed(self, message): #vers 1
        self._set_status(f"Scan failed: {message}")
        self._log(f"Scan failed: {message}")

    # - Queue

    def _job_running(self) -> bool: #vers 1
        return self.job_thread is not None and self.job_thread.isRunning()

    def _queue_paths(self, paths): #vers 1
        """Queue files with the ribbon's current choice."""
        choice = self._encode_choice()
        if not self._tools_ok or not choice[1]:
            self._set_status("Choose a HandBrake preset first")
            return
        added = sum(self.db.queue(path, *choice) for path in paths)
        self._refresh_media()
        self._set_status(f"{added} queued" if added else "Nothing to queue")

    def _queue_selected(self): #vers 1
        self._queue_paths(self._selected_paths())

    def _queue_all_new(self): #vers 1
        """Queue every New file that the filter shows."""
        self._queue_paths([r["path"] for r in self.db.rows() if r["status"] == "NEW"
                           and not self.media_table.isRowHidden(self._row_items[r["path"]]["items"][0].row())])

    def _work_dir(self) -> Path: #vers 1
        """Local folder for encodes before the copy."""
        chosen = self.config.get("work_dir")
        return Path(chosen).expanduser() if chosen else self.data_dir / "work"

    def _start_queue(self): #vers 1
        if self._job_running() or not self._tools_ok:
            return
        if self.db.next_queued() is None:
            self._set_status("The queue is empty")
            return
        self.job_thread = JobThread(self.db_path, self.config, self.user_presets, self._work_dir(), self)
        self.job_thread.progress.connect(self._job_progress)
        self.job_thread.job_done.connect(self._job_done)
        self.job_thread.failed.connect(self._queue_failed)
        self.job_thread.finished.connect(self._queue_finished)
        self.job_thread.start()
        self._job_stage = None
        self._update_actions()

    def _stop_queue(self): #vers 1
        """Stop now; the current file goes back in the queue."""
        if self._job_running():
            self.job_thread.stop()
            self.job_label.setText("Stopping...")

    def _job_progress(self, path, stage, percent, detail): #vers 1
        self.job_progress.setValue(int(percent * 10))
        self.job_label.setText(f"{STATUS_TEXT[stage]}: {Path(path).name}   {percent:.1f}%   {detail}")
        if self._job_stage != (path, stage):
            self._job_stage = (path, stage)
            self._refresh_row(self.db.get(path))
            self._update_counts()

    def _job_done(self, path, status, message): #vers 1
        self._log(f"{STATUS_TEXT[status]}: {Path(path).name} - {message}")
        self._refresh_row(self.db.get(path))
        self._filter_rows()
        self._update_counts()
        if path in self._selected_paths():
            self._preview_timer.start()

    def _queue_failed(self, message): #vers 1
        self._set_status(f"Queue error: {message}")
        self._log(f"Queue error: {message}")

    def _queue_finished(self): #vers 1
        left = self.db.counts().get("QUEUED", 0)
        text = f"Queue stopped, {left} left" if left else "Queue finished"
        self.job_label.setText(text)
        if not self.status_label.text().startswith("Queue error"):
            self._set_status(text)
        self.job_progress.setValue(0)
        self._update_actions()

    # - Drives

    def _toggle_drives(self): #vers 1
        """Run the Pi Drives script, then recheck locations."""
        command = Path(self.config.get("drives_command")).expanduser()
        if not command.is_file():
            self._set_status(f"Drives script not found: {command}")
            return
        if self._job_running():
            self._set_status("Stop the queue before changing the mounts")
            return
        subprocess.Popen([str(command)], stdin=subprocess.DEVNULL, start_new_session=True)
        self._set_status("Drives script started")
        for delay in (3000, 10000):
            QTimer.singleShot(delay, self._refresh_locations)

    # - Transfer

    def _start_transfer(self, test_only=False): #vers 1
        """One pass; skipped while another is running."""
        if self.transfer_thread is not None and self.transfer_thread.isRunning():
            return
        keys = ("ssh_host", "ssh_port", "ssh_key", "export_dir", "import_dir",
                "remote_export_dir", "remote_import_dir", "transfer_stable_seconds")
        self.transfer_thread = TransferThread({k: self.config.get(k) for k in keys}, test_only, self)
        self.transfer_thread.line.connect(self.transfer_log.appendPlainText)
        self.transfer_thread.done.connect(self._transfer_done)
        self.transfer_thread.start()
        self.transfer_btn.setEnabled(False)

    def _transfer_now(self): #vers 1
        self._start_transfer()

    def _test_transfer(self): #vers 1
        self._start_transfer(test_only=True)

    def _transfer_done(self, sent, fetched, problem): #vers 1
        """Report; errors switch the repeat off."""
        self.transfer_btn.setEnabled(True)
        if problem:
            self.auto_transfer.setChecked(False)
            self.transfer_log.appendPlainText(problem)
            self._set_status("Transfer failed - see the Transfer tab")
        elif sent or fetched:
            self._set_status(f"Transfer: {sent} sent, {fetched} received")

    def _auto_transfer_toggled(self, on): #vers 1
        if on:
            self._transfer_timer.start(30000)
            self._transfer_now()
        else:
            self._transfer_timer.stop()

    def _stop_threads(self): #vers 1
        """Finish every thread before the window goes."""
        self._transfer_timer.stop()
        self._preview_timer.stop()
        self.frame_thread.finish()
        for thread in (self.scan_thread, self.job_thread):
            if thread is not None:
                thread.requestInterruption()
        for thread in (self.scan_thread, self.job_thread, self.tools_thread,
                       self.frame_thread, self.transfer_thread):
            if thread is not None:
                thread.wait()
