#!/usr/bin/env python3
#this belongs in apps/core/media_jobs.py - Version: 2
# X-Seti - December16 2026 - Media Archival Workshop - Job runner

"""
Jobs - encode locally, check, copy beside the source, record the result.
"""

##class JobRunner: -
# _deliver
# _encode
# __init__
# run_next

import hashlib
import time
from pathlib import Path

from apps.core import media_encoder as enc
from apps.core.media_transfer import TransferError, TransferStopped, copy_checked


class JobRunner: #vers 1
    """Runs queued jobs one at a time. Originals are only ever read."""

    def __init__(self, database, config, user_presets, work_dir, progress, stop): #vers 1
        self.db = database
        self.cfg = config
        self.user_presets = user_presets
        self.work_dir = Path(work_dir)
        self.progress = progress                    # (path, stage, percent, detail)
        self.stop = stop

    def run_next(self): #vers 1
        """Run one job; returns (path, status, message) or None when empty."""
        job = self.db.next_queued()
        if job is None:
            return None
        source = Path(job["path"])
        try:
            if not (job["work_path"] and Path(job["work_path"]).is_file()):
                job = self._encode(source, job)
                if job is None:
                    return str(source), "SKIPPED", self.db.get(source)["error"]
            self._deliver(source, job)
        except (enc.EncodeStopped, TransferStopped):
            self.db.update(source, status="QUEUED")
            return str(source), "QUEUED", "Stopped"
        except TransferError as e:                  # encode kept, only the copy repeats
            self.db.update(source, status="COPY_FAILED", error=str(e))
            return str(source), "COPY_FAILED", str(e)
        except (enc.EncodeError, OSError, ValueError, KeyError) as e:
            self.db.update(source, status="FAILED", error=str(e) or repr(e))
            return str(source), "FAILED", str(e) or repr(e)
        return str(source), "DONE", job["output_path"]

    def _encode(self, source, job): #vers 1
        """Encode into the work folder; None when the output exists already."""
        self.work_dir.mkdir(parents=True, exist_ok=True)
        if not source.is_file():
            raise enc.EncodeError("Source file not found - is the drive mounted?")
        cli = self.cfg.get("handbrake_command")
        doc = enc.preset_document(cli, job["preset"], self.user_presets, self.work_dir)
        if job["mode"] == "av1":
            if job["encoder"] not in enc.list_encoders(cli):
                raise enc.EncodeError(f"HandBrake cannot use {job['encoder']} on this machine")
            doc = enc.make_av1_document(doc, job["encoder"], job["quality"])
        target = enc.target_path(source, doc, self.cfg.get("mp4_extension"))
        if target.exists():
            self.db.update(source, status="SKIPPED", error=f"Already exists: {target.name}")
            return None
        key = hashlib.sha1(str(source).encode("utf-8", "surrogateescape")).hexdigest()[:16]
        work = self.work_dir / f"{key}{target.suffix}"
        work.unlink(missing_ok=True)
        self.db.update(source, status="ENCODING", output_path=str(target),
                       finished=None, work_path=None)
        try:
            enc.encode(cli, source, work, doc,
                       lambda pct, fps, eta: self.progress(str(source), "ENCODING", pct,
                                                           f"{fps} fps   ETA {eta}" if fps else ""),
                       self.stop)
            if self.cfg.get("check_duration"):
                enc.check_duration(source, work)
        except BaseException:
            work.unlink(missing_ok=True)
            raise
        self.db.update(source, work_path=str(work))
        return self.db.get(source)

    def _deliver(self, source, job): #vers 1
        """Checked copy to the target, then drop the work file."""
        work, target = Path(job["work_path"]), Path(job["output_path"])
        self.db.update(source, status="COPYING")
        digest = copy_checked(work, target,
                              lambda pct: self.progress(str(source), "COPYING", pct, ""), self.stop)
        self.db.update(source, status="DONE", output_size=target.stat().st_size, sha256=digest,
                       work_path=None, error=None, finished=time.time())
        work.unlink(missing_ok=True)
