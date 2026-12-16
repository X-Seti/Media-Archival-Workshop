#!/usr/bin/env python3
#this belongs in apps/core/media_scanner.py - Version: 2
# X-Seti - December16 2026 - Media Archival Workshop - Location scanner

"""
Scanner - finds finished video files in the saved locations.
"""

##Methods list -
# iter_videos
# scan_locations

import os
import time
from pathlib import Path

VIDEO_EXTENSIONS = {".mp4", ".mkv", ".avi", ".mov", ".wmv", ".flv", ".webm",
                    ".m4v", ".mpg", ".mpeg", ".ts", ".m2ts"}


def iter_videos(root, recursive=True): #vers 1
    """Yield video paths; hidden files and folders are skipped."""
    for folder, dirs, files in os.walk(root):
        dirs[:] = sorted(d for d in dirs if not d.startswith(".")) if recursive else []
        for name in sorted(files):
            if not name.startswith(".") and Path(name).suffix.lower() in VIDEO_EXTENSIONS:
                yield Path(folder) / name


def scan_locations(locations, database, min_bytes, stable_seconds, stop=lambda: False) -> dict: #vers 1
    """Register finished videos; returns the counts."""
    result = {"found": 0, "new": 0, "small": 0, "busy": 0, "outputs": 0, "offline": []}
    for loc in locations:
        if not loc.get("enabled", True):
            continue
        root = Path(loc["path"]).expanduser()
        if not root.is_dir():
            result["offline"].append(loc["name"])
            continue
        for path in iter_videos(root, loc.get("recursive", True)):
            if stop():
                return result
            try:
                st = path.stat()
            except OSError:                         # vanished or drive dropped
                continue
            if database.is_output(path):
                result["outputs"] += 1
            elif st.st_size < min_bytes:
                result["small"] += 1
            elif time.time() - st.st_mtime < stable_seconds:
                result["busy"] += 1
            else:
                result["found"] += 1
                result["new"] += database.register(path, st.st_size, st.st_mtime)
    return result
