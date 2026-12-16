#!/usr/bin/env python3
#this belongs in apps/core/media_database.py - Version: 2
# X-Seti - December16 2026 - Media Archival Workshop - Media database

"""
Media database - every known file, its job settings and result.
"""

##class MediaDatabase: -
# close
# counts
# get
# __init__
# is_output
# next_queued
# queue
# register
# remove
# reset_interrupted
# rows
# update

import sqlite3
import time

ACTIVE = ("QUEUED", "ENCODING", "COPYING")

_SCHEMA = """
CREATE TABLE IF NOT EXISTS media (
    path TEXT PRIMARY KEY, size INTEGER, modified REAL, status TEXT,
    mode TEXT, preset TEXT, encoder TEXT, quality REAL,
    output_path TEXT, output_size INTEGER, sha256 TEXT,
    work_path TEXT, error TEXT, added REAL, queued REAL, finished REAL)
"""


class MediaDatabase: #vers 1
    """One connection per thread; each change commits at once."""

    def __init__(self, path): #vers 1
        self.db = sqlite3.connect(str(path), timeout=30, isolation_level=None)
        self.db.row_factory = sqlite3.Row
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.execute(_SCHEMA)

    def close(self): #vers 1
        self.db.close()

    def get(self, path): #vers 1
        return self.db.execute("SELECT * FROM media WHERE path=?", (str(path),)).fetchone()

    def rows(self) -> list: #vers 1
        return self.db.execute("SELECT * FROM media ORDER BY path").fetchall()

    def counts(self) -> dict: #vers 1
        return dict(self.db.execute("SELECT status, COUNT(*) FROM media GROUP BY status").fetchall())

    def is_output(self, path) -> bool: #vers 1
        """True for files this app made; they are never re-encoded."""
        return self.db.execute("SELECT 1 FROM media WHERE output_path=? AND finished IS NOT NULL",
                               (str(path),)).fetchone() is not None

    def register(self, path, size, modified) -> bool: #vers 1
        """Add a found file; True when new or changed on disk."""
        row = self.get(path)
        if row is None:
            self.db.execute("INSERT INTO media (path,size,modified,status,added) VALUES (?,?,?,?,?)",
                            (str(path), size, modified, "NEW", time.time()))
            return True
        if row["status"] in ACTIVE or (row["size"] == size and row["modified"] == modified):
            return False
        self.update(path, size=size, modified=modified, status="NEW", work_path=None, error=None)
        return True

    def update(self, path, **values): #vers 1
        """Set named columns on one file."""
        cols = ",".join(f"{k}=?" for k in values)
        self.db.execute(f"UPDATE media SET {cols} WHERE path=?", (*values.values(), str(path)))

    def queue(self, path, mode, preset, encoder, quality) -> bool: #vers 1
        """Queue with its own encode settings; active jobs are left alone."""
        row = self.get(path)
        if row is None or row["status"] in ACTIVE:
            return False
        keep = row["work_path"] if row["status"] == "COPY_FAILED" else None
        self.update(path, status="QUEUED", mode=mode, preset=preset, encoder=encoder,
                    quality=quality, work_path=keep, error=None, queued=time.time())
        return True

    def next_queued(self): #vers 1
        return self.db.execute(
            "SELECT * FROM media WHERE status='QUEUED' ORDER BY queued, path LIMIT 1").fetchone()

    def reset_interrupted(self): #vers 1
        """After a crash: put half-done jobs back in the queue."""
        self.db.execute("UPDATE media SET status='QUEUED' WHERE status IN ('ENCODING','COPYING')")

    def remove(self, path) -> bool: #vers 1
        """Forget a file; the file itself is untouched."""
        row = self.get(path)
        if row is None or row["status"] in ("ENCODING", "COPYING"):
            return False
        self.db.execute("DELETE FROM media WHERE path=?", (str(path),))
        return True
