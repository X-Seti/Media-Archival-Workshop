#!/usr/bin/env python3
#this belongs in apps/core/media_config.py - Version: 2
# X-Seti - December16 2026 - Media Archival Workshop - Settings file

"""
Settings - one json shared with the ribbon and dock layout code.
"""

##Methods list -
# get_data_dir

##class MediaConfig: -
# get
# __init__
# load
# set

import json
import os
from pathlib import Path

CONFIG_KEY = "media_archival"           # file names; stays put if App_name changes

DEFAULTS = {
    "locations": [],                    # [{name, path, enabled, recursive}]
    "encode_mode": "preset",            # preset | av1
    "preset": "",
    "av1_encoder": "nvenc_av1",
    "av1_quality": 30,
    "handbrake_command": "HandBrakeCLI",
    "mp4_extension": ".m4v",
    "minimum_size_mb": 180,
    "stable_seconds": 300,
    "check_duration": True,
    "work_dir": "",                     # empty: <data dir>/work
    "ssh_host": "",
    "ssh_port": 0,                      # 0: from ~/.ssh/config
    "ssh_key": "",
    "export_dir": "~/Desktop/export",
    "import_dir": "~/Desktop/import",
    "remote_export_dir": "Desktop/export",
    "remote_import_dir": "Desktop/import",
    "transfer_stable_seconds": 60,
    "drives_command": "~/bin/purplepi-drives.sh",
    "window": [],
}


def get_data_dir() -> Path: #vers 1
    """Database and work files, outside tmpfs caches."""
    base = os.environ.get("XDG_DATA_HOME") or str(Path.home() / ".local" / "share")
    path = Path(base) / CONFIG_KEY
    path.mkdir(parents=True, exist_ok=True)
    return path


class MediaConfig: #vers 1
    """Known keys with defaults; other keys in the file are kept."""

    def __init__(self, path): #vers 1
        self.path = Path(path)

    def load(self) -> dict: #vers 1
        """Whole file as a dict."""
        if not self.path.exists():
            return {}
        return json.loads(self.path.read_text(encoding="utf-8") or "{}")

    def get(self, key): #vers 1
        """Saved value or its default."""
        return self.load().get(key, DEFAULTS.get(key))

    def set(self, **values): #vers 1
        """Save values, re-reading first so layout keys survive."""
        data = self.load()
        data.update(values)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(data, indent=2), encoding="utf-8")
        tmp.replace(self.path)
