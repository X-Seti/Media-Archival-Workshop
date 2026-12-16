#!/usr/bin/env python3
#this belongs in root /launch.py - Version: 3
# X-Seti - December16 2026 - Media Archival Workshop - Launcher

"""
Launcher - starts the workshop; only one copy runs at a time.
"""

import os
import sys
from pathlib import Path

##Methods list -
# configure_display
# main

root_dir = Path(__file__).resolve().parent
sys.path.insert(0, str(root_dir))


def configure_display(): #vers 1
    """Same Qt platform as the other workshops on Wayland."""
    if os.environ.get("WAYLAND_DISPLAY"):
        os.environ.setdefault("QT_QPA_PLATFORM", "xcb")


def main() -> int: #vers 2
    configure_display()
    try:
        from PyQt6.QtCore import QLockFile
        from PyQt6.QtWidgets import QApplication, QMessageBox
    except ImportError as e:
        print(f"ERROR: {e}\n  pip install -r requirements.txt")
        return 1
    from apps.app_info import App_name
    from apps.components.Media_Archival.media_archival_workshop import open_media_archival_workshop
    from apps.core.media_config import get_data_dir
    app = QApplication(sys.argv)
    app.setApplicationName(App_name)
    app.setStyle("Fusion")                          # Kvantum / Breeze paint over our themes
    lock = QLockFile(str(get_data_dir() / "running.lock"))
    lock.setStaleLockTime(0)                        # only a dead process frees it
    if not lock.tryLock(100):
        QMessageBox.information(None, App_name, f"{App_name} is already running.")
        return 0
    window = open_media_archival_workshop()
    code = app.exec()
    del window
    return code


if __name__ == "__main__":
    sys.exit(main())
