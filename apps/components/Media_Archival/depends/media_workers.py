#!/usr/bin/env python3
#this belongs in apps/components/Media_Archival/depends/media_workers.py - Version: 2
# X-Seti - December16 2026 - Media Archival Workshop - Background threads

"""
Workers - scan, encode, frame grab, HandBrake lookup and SSH transfer threads.
"""

##class FrameThread: -
# finish
# _grab
# __init__
# request
# request_thumbs
# run

##class JobThread: -
# __init__
# run
# stop

##class ScanThread: -
# __init__
# run

##class ToolsThread: -
# __init__
# run

##class TransferThread: -
# __init__
# run

import shutil
import subprocess
from pathlib import Path

from PyQt6.QtCore import QMutex, QMutexLocker, QThread, QWaitCondition, pyqtSignal
from PyQt6.QtGui import QImage

from apps.core import media_encoder as enc
from apps.core import media_transfer as mt
from apps.core.media_database import MediaDatabase
from apps.core.media_jobs import JobRunner
from apps.core.media_scanner import scan_locations


class ToolsThread(QThread): #vers 1
    """Asks HandBrakeCLI for its presets and usable AV1 encoders."""
    ready = pyqtSignal(list, list, str)             # presets, av1 encoders, problem

    def __init__(self, cli, parent=None): #vers 1
        super().__init__(parent)
        self.cli = cli

    def run(self): #vers 1
        missing = [t for t in (self.cli, "ffmpeg", "ffprobe") if not shutil.which(t)]
        if missing:
            self.ready.emit([], [], "Not installed: " + ", ".join(missing))
            return
        try:
            encoders = enc.list_encoders(self.cli)
            self.ready.emit(enc.builtin_presets(self.cli),
                            [e for e in enc.AV1_HARDWARE if e in encoders], "")
        except (OSError, subprocess.SubprocessError) as e:
            self.ready.emit([], [], f"HandBrakeCLI does not run: {e}")


class ScanThread(QThread): #vers 1
    """Scans the locations with its own database connection."""
    done = pyqtSignal(dict)
    failed = pyqtSignal(str)

    def __init__(self, db_path, locations, min_bytes, stable, parent=None): #vers 1
        super().__init__(parent)
        self.args = (db_path, locations, min_bytes, stable)

    def run(self): #vers 1
        db_path, locations, min_bytes, stable = self.args
        db = MediaDatabase(db_path)
        try:
            self.done.emit(scan_locations(locations, db, min_bytes, stable, self.isInterruptionRequested))
        except Exception as e:
            self.failed.emit(str(e))
        finally:
            db.close()


class JobThread(QThread): #vers 1
    """Runs the queue until empty or stopped."""
    progress = pyqtSignal(str, str, float, str)     # path, stage, percent, detail
    job_done = pyqtSignal(str, str, str)            # path, status, message
    failed = pyqtSignal(str)

    def __init__(self, db_path, config, user_presets, work_dir, parent=None): #vers 1
        super().__init__(parent)
        self.args = (db_path, config, user_presets, work_dir)

    def stop(self): #vers 1
        self.requestInterruption()

    def run(self): #vers 1
        db_path, config, presets, work_dir = self.args
        db = MediaDatabase(db_path)
        try:
            runner = JobRunner(db, config, presets, work_dir, self.progress.emit,
                               self.isInterruptionRequested)
            while not self.isInterruptionRequested():
                result = runner.run_next()
                if result is None:
                    break
                self.job_done.emit(*result)
        except Exception as e:
            self.failed.emit(str(e) or repr(e))
        finally:
            db.close()


class FrameThread(QThread): #vers 1
    """Grabs frames; the newest preview request wins, thumbnails wait."""
    frame = pyqtSignal(str, str, QImage, dict)      # source path, source|output, image, info
    thumb = pyqtSignal(str, QImage)

    def __init__(self, parent=None): #vers 1
        super().__init__(parent)
        self._mutex, self._wake = QMutex(), QWaitCondition()
        self._want, self._thumbs, self._quit = None, [], False
        self._info = {}

    def request(self, source, output, position): #vers 1
        """Preview both files at position 0..1."""
        with QMutexLocker(self._mutex):
            self._want = (source, output, position)
            self._wake.wakeOne()

    def request_thumbs(self, paths): #vers 1
        """Replace the thumbnail list with the rows on screen."""
        with QMutexLocker(self._mutex):
            self._thumbs = list(paths)
            self._wake.wakeOne()

    def finish(self): #vers 1
        with QMutexLocker(self._mutex):
            self._quit = True
            self._wake.wakeOne()

    def _grab(self, path, position, width): #vers 1
        """(image, info) at a position; empty image when unreadable."""
        st = Path(path).stat()
        key = (path, st.st_size, st.st_mtime)
        info = self._info.get(key)
        if info is None:
            info = self._info[key] = enc.probe(path)
        seconds = f"{max(0.0, info['duration'] * min(position, 0.99)):.3f}"
        out = subprocess.run(
            ["ffmpeg", "-v", "error", "-ss", seconds, "-i", path, "-map", "0:V:0", "-frames:v", "1",
             "-vf", f"scale=iw*sar:ih,scale='min({width},iw)':-2,setsar=1", "-f", "image2pipe", "-c:v", "bmp", "-"],
            stdin=subprocess.DEVNULL, capture_output=True, timeout=60)
        return QImage.fromData(out.stdout), info

    def run(self): #vers 1
        while True:
            with QMutexLocker(self._mutex):
                while not (self._quit or self._want or self._thumbs):
                    self._wake.wait(self._mutex)
                if self._quit:
                    return
                want, self._want = self._want, None
                small = self._thumbs.pop(0) if want is None else None
            jobs = ([("source", want[0]), ("output", want[1])] if want else [("thumb", small)])
            for kind, path in jobs:
                image, info = QImage(), {}
                if path:
                    try:
                        image, info = self._grab(path, want[2] if want else 0.1, 1920 if want else 160)
                    except (OSError, ValueError, subprocess.SubprocessError) as e:
                        info = {"error": str(e)}
                if kind == "thumb":
                    self.thumb.emit(path, image)
                else:
                    self.frame.emit(want[0], kind, image, info)


class TransferThread(QThread): #vers 1
    """One pass: export to the other machine, then its export to here."""
    line = pyqtSignal(str)
    done = pyqtSignal(int, int, str)                # sent, fetched, problem

    def __init__(self, options, test_only=False, parent=None): #vers 1
        super().__init__(parent)
        self.opt, self.test_only = options, test_only

    def run(self): #vers 1
        o, sent, got = self.opt, [], []
        try:
            ssh = mt.build_ssh_command(o["ssh_port"], o["ssh_key"])
            if self.test_only:
                self.line.emit("Connected to " + mt.test_ssh_connection(o["ssh_host"], o["ssh_port"], o["ssh_key"]))
                self.done.emit(0, 0, "")
                return
            age = o["transfer_stable_seconds"]
            ready, busy = mt.finished_files(o["export_dir"], age)
            if busy:
                self.line.emit(f"{busy} file(s) still being written - waiting")
            if ready:
                sent = mt.send_files(o["ssh_host"], ssh, o["export_dir"], o["remote_import_dir"], ready)
                for name in sent:
                    self.line.emit(f"sent: {name}")
            waiting = mt.remote_finished_files(o["ssh_host"], ssh, o["remote_export_dir"], age)
            if waiting:
                got = mt.fetch_files(o["ssh_host"], ssh, o["remote_export_dir"], o["import_dir"], waiting)
                for name in got:
                    self.line.emit(f"received: {name}")
            self.done.emit(len(sent), len(got), "")
        except (mt.TransferError, OSError, subprocess.SubprocessError) as e:
            self.done.emit(len(sent), len(got), str(e))
