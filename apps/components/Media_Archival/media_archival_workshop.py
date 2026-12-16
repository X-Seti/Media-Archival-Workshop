#!/usr/bin/env python3
#this belongs in apps/components/Media_Archival/media_archival_workshop.py - Version: 3
# X-Seti - December16 2026 - Media Archival Workshop - Main window

"""
Media archival workshop - main window, built on the COL Workshop layout.
"""

import sys
from pathlib import Path

_root = str(Path(__file__).resolve().parents[3])
if _root not in sys.path:
    sys.path.insert(0, _root)

from PyQt6.QtCore import QTimer, pyqtSignal, Qt
from PyQt6.QtGui import QFont
from PyQt6.QtWidgets import QWidget

from apps.app_info import App_name
from apps.components.Media_Archival.depends.media_core_logic_func import MediaCoreLogicMixin
from apps.components.Media_Archival.depends.media_list_func import MediaListMixin
from apps.components.Media_Archival.depends.media_presets_func import MediaPresetsMixin
from apps.components.Media_Archival.depends.media_settings_func import MediaSettingsMixin
from apps.components.Media_Archival.depends.media_setup_ui_func import MediaSetupUIMixin
from apps.components.Media_Archival.depends.media_win_func import MediaWindowMixin
from apps.components.Media_Archival.depends.media_workers import FrameThread
from apps.core.media_config import CONFIG_KEY, MediaConfig, get_data_dir
from apps.core.media_database import MediaDatabase
from apps.gui.tool_menu_mixin import ToolMenuMixin
from apps.methods.app_fonts import global_fonts, load_fonts
from apps.methods.dock_panels import DockPanelsMixin
from apps.methods.edge_cursor import install_edge_cursor_reset
from apps.methods.img_factory_settings import get_user_config_dir
from apps.methods.imgfactory_svg_icons import SVGIconFactory
from apps.methods.ribbon_dialog import RibbonIconsMixin
from apps.utils.app_settings_system import AppSettings

##Methods list -
# open_media_archival_workshop

##class MediaArchivalWorkshop: -
# __init__

##Mixins (depends/) -
# MediaWindowMixin - media_win_func.py
# MediaSetupUIMixin - media_setup_ui_func.py
# MediaCoreLogicMixin - media_core_logic_func.py
# MediaListMixin - media_list_func.py
# MediaPresetsMixin - media_presets_func.py
# MediaSettingsMixin - media_settings_func.py


class MediaArchivalWorkshop(MediaWindowMixin, MediaSetupUIMixin, MediaCoreLogicMixin, MediaListMixin,
                            MediaPresetsMixin, MediaSettingsMixin, RibbonIconsMixin, DockPanelsMixin, ToolMenuMixin, QWidget): #vers 1
    """Main window."""

    workshop_closed = pyqtSignal()
    window_closed = pyqtSignal()
    _OUTER_LAYOUT_VERSION = 1                       # bump when the docks change

    def __init__(self, parent=None, main_window=None): #vers 1
        super().__init__(parent)
        install_edge_cursor_reset()
        self.main_window = main_window
        self.standalone_mode, self.is_docked = True, False
        self.App_name = App_name                    # read by App Settings System
        self.app_settings = AppSettings()
        self.icon_factory = SVGIconFactory()
        self.button_display_mode = "both"
        load_fonts()
        fonts = global_fonts(self.app_settings.current_settings)
        self.title_font, self.panel_font, self.button_font = fonts["title"], fonts["panel"], fonts["button"]
        self.infobar_font, self.body_font = fonts["info"], fonts["body"]
        self.section_title_font = QFont(self.panel_font.family(), 11, QFont.Weight.Bold)
        self.setFont(self.body_font)

        self.config = MediaConfig(get_user_config_dir() / f"{CONFIG_KEY}.json")
        self.data_dir = get_data_dir()
        self.db_path = self.data_dir / "media.db"
        self.db = MediaDatabase(self.db_path)
        self.db.reset_interrupted()
        self.scan_thread = self.job_thread = self.transfer_thread = self.tools_thread = None
        self._tools_ok, self._job_stage, self.user_presets = False, None, {}
        self._builtin_presets = []
        self._row_items, self._thumbs = {}, {}
        self._preview_path, self._preview_info = "", {}
        self.corner_size, self.resize_corner, self.hover_corner = 20, None, None

        self._preview_timer = QTimer(self, interval=200, singleShot=True)
        self._preview_timer.timeout.connect(self._request_preview)
        self._transfer_timer = QTimer(self)
        self._transfer_timer.timeout.connect(self._transfer_now)
        self.frame_thread = FrameThread(self)
        self.frame_thread.frame.connect(self._frame_ready)
        self.frame_thread.thumb.connect(self._thumb_ready)

        self.setWindowTitle(App_name)
        self.setWindowIcon(SVGIconFactory.disc_app_icon(64))
        self.setWindowFlags(Qt.WindowType.FramelessWindowHint)
        self.setMouseTracking(True)
        self.resize(1400, 800)
        self._restore_window()
        self.setup_ui()
        self._setup_hotkeys()
        self._refresh_icons()
        self._apply_theme()

        for combo in (self.mode_combo, self.preset_combo, self.av1_combo):
            combo.currentIndexChanged.connect(self._encode_choice_changed)
        self.quality_spin.valueChanged.connect(self._encode_choice_changed)
        self.frame_thread.start()
        self._refresh_locations()
        self._refresh_media()
        self._update_transfer_info()
        self._load_tools()


def open_media_archival_workshop(main_window=None) -> MediaArchivalWorkshop: #vers 1
    """Create and show the window."""
    window = MediaArchivalWorkshop(None, main_window)
    window.show()
    return window
