#!/usr/bin/env python3
#this belongs in apps/components/Media_Archival/depends/media_setup_ui_func.py - Version: 5
# X-Seti - December16 2026 - Media Archival Workshop - UI setup

"""
UI - titlebar, ribbons, docks, viewport and status bar (COL Workshop layout).
"""

##class MediaSetupUIMixin: -
# _apply_icon_scale
# _build_menus_into_qmenu
# _build_toolbars
# _create_centre_panel
# _create_locations_panel
# _create_log_tab
# _create_media_panel
# _create_status_bar
# _create_transfer_tab
# get_menu_title
# _log
# _panel_button
# _restore_toolbar_state
# _ribbon_config_path
# _save_toolbar_state
# _set_status
# _setup_hotkeys
# setup_ui
# _titlebar_actions
# _titlebar_title
# _title_button
# _toolbar_context_menu

from datetime import datetime

from PyQt6.QtCore import QByteArray, QSize, Qt, QTimer
from PyQt6.QtGui import QAction, QKeySequence, QShortcut
from PyQt6.QtWidgets import (
    QAbstractItemView, QCheckBox, QComboBox, QFrame, QHBoxLayout, QHeaderView, QLabel, QLineEdit,
    QListWidget, QMainWindow, QPlainTextEdit, QProgressBar, QPushButton, QSlider, QSpinBox,
    QStackedWidget, QTabBar, QTableWidget, QToolBar, QToolButton, QVBoxLayout, QWidget)

from apps.app_info import App_name
from apps.components.Media_Archival.depends.media_viewport import MediaViewport
from apps.core.media_presets import SIZES
from apps.methods.dock_panels import add_outer_dock, add_title_widget, make_outer_mw
from apps.methods.imgfactory_svg_icons import SVGIconFactory
from apps.methods.statusbar_func import register_statusbar
from apps.methods.titlebar_func import TitlebarMixin
from apps.methods.toolbar_menu import standard_toolbar_menu

COLUMNS = ["Name", "Status", "Size", "Output", "Saved", "Encode", "Folder"]
FILTERS = ["All", "New", "Queued", "Done", "Problems"]


class MediaSetupUIMixin(TitlebarMixin): #vers 1
    """Builds the window; behaviour lives in the other mixins."""

    _RIBBON_LAYOUT_VERSION = 1                      # bump when the ribbon set changes

    def get_menu_title(self) -> str: #vers 1
        return App_name

    def _titlebar_title(self) -> str: #vers 1
        return App_name

    def _titlebar_actions(self, layout): #vers 1
        """Scan, Start, Stop."""
        self.scan_btn = self._tb_button('search_icon', "Scan", "Scan locations (F5)", self._scan)
        self.start_btn = self._tb_button('play_icon', "Start", "Start the queue (Ctrl+Return)", self._start_queue)
        self.stop_btn = self._tb_button('stop_icon', "Stop", "Stop; the file stays queued", self._stop_queue)
        for button in (self.scan_btn, self.start_btn, self.stop_btn):
            layout.addWidget(button)

    def setup_ui(self): #vers 2
        """Titlebar, docks around the viewport, status bar."""
        layout = QVBoxLayout(self)
        layout.setContentsMargins(5, 5, 5, 5)
        layout.setSpacing(5)
        self._panel_buttons = []
        layout.addWidget(self._create_toolbar())
        self._outer_mw = make_outer_mw(self._create_centre_panel())
        locations = add_outer_dock(self, self._outer_mw, "Locations", self._create_locations_panel(), 180)
        media = add_outer_dock(self, self._outer_mw, "Media", self._create_media_panel(), 320)
        add_title_widget(locations, self._title_button('add_icon', "Add a folder to scan", self._add_location))
        add_title_widget(locations, self._title_button('delete_icon', "Remove the selected folder from the list; "
                                                       "files are kept", self._remove_location))
        add_title_widget(media, self.media_tabs, 1)     # right after the name
        self._outer_mw.splitDockWidget(locations, media, Qt.Orientation.Vertical)
        self._outer_docks = [locations, media]
        self._outer_mw.resizeDocks([locations, media], [120, 630], Qt.Orientation.Vertical)
        self._outer_mw.resizeDocks([media], [620], Qt.Orientation.Horizontal)
        layout.addWidget(self._outer_mw, 1)
        status = self._create_status_bar()
        layout.addWidget(status)
        register_statusbar(self, status)
        QTimer.singleShot(400, self._restore_outer_layout)
        QTimer.singleShot(400, self._restore_toolbar_state)
        self.window_closed.connect(self._save_outer_layout)
        self.window_closed.connect(self._save_toolbar_state)

    def _panel_button(self, icon, tip, slot, text="") -> QPushButton: #vers 1
        """Small themed button used inside panels."""
        button = QPushButton(text)
        button.setIcon(getattr(SVGIconFactory, icon)(16, self._get_icon_color()))
        button.setIconSize(QSize(16, 16))
        button.setToolTip(tip)
        button.clicked.connect(lambda _checked=False: slot())
        self._panel_buttons.append((button, icon))
        return button

    def _title_button(self, icon, tip, slot) -> QToolButton: #vers 1
        """Icon button for a dock title bar."""
        button = QToolButton()
        button.setIcon(getattr(SVGIconFactory, icon)(16, self._get_icon_color()))
        button.setToolTip(tip)
        button.clicked.connect(lambda _checked=False: slot())
        self._panel_buttons.append((button, icon))
        return button

    def _create_locations_panel(self) -> QWidget: #vers 2
        """Saved folders; untick to skip one. Add / Remove are in the title bar."""
        self.location_list = QListWidget()
        self.location_list.setAlternatingRowColors(True)
        self.location_list.itemChanged.connect(self._location_toggled)
        return self.location_list

    def _create_media_panel(self) -> QWidget: #vers 2
        """Media Files, Transfer and Log pages; their tabs sit in the title bar."""
        files = QWidget()
        layout = QVBoxLayout(files)
        layout.setContentsMargins(2, 2, 2, 2)
        layout.setSpacing(3)
        row = QHBoxLayout()
        self.search_box = QLineEdit()
        self.search_box.setPlaceholderText("Search files...")
        self.search_box.setClearButtonEnabled(True)
        self.search_box.textChanged.connect(self._filter_rows)
        self.filter_combo = QComboBox()
        self.filter_combo.addItems(FILTERS)
        self.filter_combo.setToolTip("Show files by status")
        self.filter_combo.currentIndexChanged.connect(self._filter_rows)
        row.addWidget(self.search_box, 1)
        row.addWidget(self.filter_combo)
        row.addWidget(self._panel_button('view_icon',
                                         "Thumbnails / details", self._toggle_media_view))
        layout.addLayout(row)

        self.media_table = QTableWidget(0, len(COLUMNS))
        self.media_table.setHorizontalHeaderLabels(COLUMNS)
        self.thumb_table = QTableWidget(0, 2)
        self.thumb_table.setHorizontalHeaderLabels(["Preview", "Details"])
        self.thumb_table.setIconSize(QSize(112, 64))
        self.thumb_table.setColumnWidth(0, 124)
        for table in (self.media_table, self.thumb_table):
            table.setAlternatingRowColors(True)
            table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
            table.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
            table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
            table.verticalHeader().setVisible(False)
            table.horizontalHeader().setStretchLastSection(True)
            table.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
            table.customContextMenuRequested.connect(self._media_menu)
            table.itemSelectionChanged.connect(self._selection_changed)
        self.media_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
        for column, width in enumerate((240, 90, 80, 80, 60, 150)):
            self.media_table.setColumnWidth(column, width)
        self.thumb_table.verticalScrollBar().valueChanged.connect(self._queue_thumbs)
        self.media_stack = QStackedWidget()
        self.media_stack.addWidget(self.media_table)
        self.media_stack.addWidget(self.thumb_table)
        layout.addWidget(self.media_stack)

        pages = QStackedWidget()
        self.media_tabs = QTabBar()
        self.media_tabs.setDrawBase(False)
        self.media_tabs.setExpanding(False)
        self.media_tabs.setUsesScrollButtons(True)      # narrow panel: tabs scroll
        self.media_tabs.currentChanged.connect(pages.setCurrentIndex)
        for name, page in (("Media Files", files), ("Transfer", self._create_transfer_tab()),
                           ("Log", self._create_log_tab())):
            pages.addWidget(page)
            self.media_tabs.addTab(name)
        return pages

    def _create_transfer_tab(self) -> QWidget: #vers 1
        """Export / import with the other machine."""
        tab = QWidget()
        layout = QVBoxLayout(tab)
        self.transfer_info = QLabel()
        self.transfer_info.setWordWrap(True)
        layout.addWidget(self.transfer_info)
        row = QHBoxLayout()
        self.transfer_btn = self._panel_button('export_icon', "Send export, then fetch theirs",
                                               self._transfer_now, "Transfer now")
        row.addWidget(self.transfer_btn)
        row.addWidget(self._panel_button('check_icon', "Check the SSH connection",
                                         self._test_transfer, "Test"))
        row.addWidget(self._panel_button('settings_icon', "Host and folders",
                                         lambda: self._show_workshop_settings("Transfer"), "Setup"))
        self.auto_transfer = QCheckBox("Every 30 seconds")
        self.auto_transfer.setToolTip("Keep moving finished files while this is open")
        self.auto_transfer.toggled.connect(self._auto_transfer_toggled)
        row.addWidget(self.auto_transfer)
        row.addStretch()
        layout.addLayout(row)
        self.transfer_log = QPlainTextEdit(readOnly=True)
        self.transfer_log.setMaximumBlockCount(2000)
        layout.addWidget(self.transfer_log)
        return tab

    def _create_log_tab(self) -> QWidget: #vers 1
        self.log_view = QPlainTextEdit(readOnly=True)
        self.log_view.setMaximumBlockCount(5000)
        return self.log_view

    def _create_centre_panel(self) -> QWidget: #vers 1
        """Ribbons around the viewport; position and progress below."""
        panel = QFrame()
        panel.setFrameStyle(QFrame.Shape.StyledPanel)
        outer = QVBoxLayout(panel)
        outer.setContentsMargins(4, 4, 4, 4)
        self._inner_mw = QMainWindow()
        self._inner_mw.setWindowFlags(Qt.WindowType.Widget)
        central = QWidget()
        layout = QVBoxLayout(central)
        layout.setContentsMargins(0, 0, 0, 0)
        self.preview_widget = MediaViewport()
        layout.addWidget(self.preview_widget, 1)
        self.position_slider = QSlider(Qt.Orientation.Horizontal)
        self.position_slider.setRange(0, 1000)
        self.position_slider.setValue(250)
        self.position_slider.setToolTip("Position in the video")
        self.position_slider.valueChanged.connect(lambda _v: self._preview_timer.start())
        layout.addWidget(self.position_slider)
        self.info_label = QLabel(" ")
        self.info_label.setWordWrap(True)
        self.info_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        layout.addWidget(self.info_label)
        self.job_label = QLabel("Queue stopped")
        self.job_progress = QProgressBar()
        self.job_progress.setRange(0, 1000)
        self.job_progress.setFormat("")
        layout.addWidget(self.job_label)
        layout.addWidget(self.job_progress)
        self._inner_mw.setCentralWidget(central)
        self._build_toolbars(self._inner_mw)
        outer.addWidget(self._inner_mw)
        return panel

    def _build_toolbars(self, mw): #vers 3
        """Encode, Queue, Library and View ribbons."""
        self._ribbon_actions = []
        px = self.config.load().get("icon_scale", 20)

        def _tb(name) -> QToolBar: #vers 1
            tb = QToolBar(name, mw)
            tb.setObjectName(name)
            tb.setIconSize(QSize(px, px))
            tb.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
            tb.customContextMenuRequested.connect(lambda pos, t=tb: self._toolbar_context_menu(t, pos))
            mw.addToolBar(tb)
            return tb

        def _act(tb, name, icon, slot, checkable=False) -> QAction: #vers 1
            fn = getattr(SVGIconFactory, icon)
            act = QAction(fn(color=self._get_icon_color()), name, mw)
            act.setToolTip(name)
            act.setCheckable(checkable)
            act.triggered.connect(lambda _checked=False: slot())
            tb.addAction(act)
            self._ribbon_actions.append({'action': act, 'toolbar': tb, 'name': name,
                                         'icon_fn': fn, 'checkable': checkable})
            return act

        tb = _tb("Encode")
        self.mode_combo = QComboBox()
        self.mode_combo.addItem("HandBrake preset", "preset")
        self.mode_combo.addItem("AV1 (hardware)", "av1")
        self.mode_combo.setToolTip("AV1 keeps the preset's size, audio and filters")
        self.preset_combo = QComboBox()
        self.preset_combo.setMinimumWidth(170)
        self.preset_combo.setMaximumWidth(300)
        self.preset_combo.setToolTip("HandBrake preset; yours are listed first")
        self.av1_combo = QComboBox()
        self.av1_combo.setToolTip("AV1 encoder on this machine")
        self.quality_spin = QSpinBox()
        self.quality_spin.setRange(1, 63)
        self.quality_spin.setPrefix("Q ")
        self.quality_spin.setToolTip("AV1 quality: lower is better and bigger")
        for widget in (self.mode_combo, self.preset_combo, self.av1_combo, self.quality_spin):
            tb.addWidget(widget).setObjectName(widget.toolTip())
        tb.addSeparator()
        self._size_acts = {}
        for size in SIZES:
            act = QAction(f"{size}p", mw)
            act.setCheckable(True)
            act.setToolTip(f"This preset at {size}p")
            act.triggered.connect(lambda _checked=False, s=size: self._set_size(s))
            tb.addAction(act)
            self._size_acts[size] = act
        tb.addSeparator()
        _act(tb, "Import HandBrake Presets", 'open_icon', self._import_presets)
        _act(tb, "Export HandBrake Presets", 'save_icon', self._export_presets)
        mw.addToolBarBreak()

        tb = _tb("Queue")
        self.queue_act = _act(tb, "Queue Selected", 'add_icon', self._queue_selected)
        self.queue_new_act = _act(tb, "Queue All New", 'package_icon', self._queue_all_new)
        self.start_act = _act(tb, "Start Queue", 'play_icon', self._start_queue)
        self.stop_act = _act(tb, "Stop Queue", 'stop_icon', self._stop_queue)
        _act(tb, "Remove From List", 'delete_icon', self._remove_selected)

        tb = _tb("Library")
        _act(tb, "Add Location", 'folder_icon', self._add_location)
        self.scan_act = _act(tb, "Scan Locations", 'search_icon', self._scan)
        _act(tb, "Mount / Unmount Drives", 'scan_drive_icon', self._toggle_drives)

        tb = _tb("View")
        self._view_acts = {
            "source": _act(tb, "Source", 'import_icon', lambda: self._set_view("source"), True),
            "compare": _act(tb, "Compare", 'flip_vert_icon', lambda: self._set_view("compare"), True),
            "output": _act(tb, "Output", 'export_icon', lambda: self._set_view("output"), True)}
        self._view_acts["compare"].setChecked(True)
        tb.addSeparator()
        _act(tb, "Zoom In", 'zoom_in_icon', lambda: self.preview_widget.zoom(1.25))
        _act(tb, "Zoom Out", 'zoom_out_icon', lambda: self.preview_widget.zoom(0.8))
        _act(tb, "Fit", 'fit_icon', self.preview_widget.fit)
        tb.addSeparator()
        _act(tb, "Back", 'arrow_left_icon', lambda: self._step_position(-25))
        _act(tb, "Forward", 'arrow_right_icon', lambda: self._step_position(25))

    def _build_menus_into_qmenu(self, menu): #vers 1
        """One sub-menu per ribbon, then Ribbon Manager and About."""
        for tb in self._inner_mw.findChildren(QToolBar):
            acts = [e['action'] for e in self._ribbon_actions if e['toolbar'] is tb]
            if acts:
                menu.addMenu(tb.windowTitle()).addActions(acts)
        menu.addSeparator()
        menu.addAction("Settings...", self._show_workshop_settings)
        menu.addAction("Ribbon Manager...", self.open_ribbon_manager)
        menu.addAction("About", self._show_about)

    def _toolbar_context_menu(self, toolbar, pos): #vers 1
        """Shared ribbon right-click menu."""
        menu = standard_toolbar_menu(self, self._inner_mw.findChildren(QToolBar),
                                     self.config.load().get("icon_scale", 20), toolbar)
        menu.exec(toolbar.mapToGlobal(pos))

    def _apply_icon_scale(self, px): #vers 1
        """Ribbon icon size, saved."""
        for tb in self._inner_mw.findChildren(QToolBar):
            tb.setIconSize(QSize(px, px))
        self.config.set(icon_scale=px)

    def _ribbon_config_path(self): #vers 1
        """Settings json, shared by ribbons and docks."""
        return self.config.path

    def _save_toolbar_state(self): #vers 1
        state = self._inner_mw.saveState(self._RIBBON_LAYOUT_VERSION)
        self.config.set(toolbar_state=state.toHex().data().decode())

    def _restore_toolbar_state(self): #vers 1
        """Saved ribbon places; every ribbon stays visible."""
        saved = self.config.load().get("toolbar_state")
        if saved:
            self._inner_mw.restoreState(QByteArray.fromHex(saved.encode()), self._RIBBON_LAYOUT_VERSION)
        for tb in self._inner_mw.findChildren(QToolBar):
            tb.setVisible(True)

    def _create_status_bar(self) -> QWidget: #vers 1
        bar = QFrame()
        bar.setFrameStyle(QFrame.Shape.StyledPanel | QFrame.Shadow.Sunken)
        bar.setFixedHeight(24)
        layout = QHBoxLayout(bar)
        layout.setContentsMargins(5, 0, 20, 0)
        self.status_label = QLabel("Ready")
        self.count_label = QLabel()
        layout.addWidget(self.status_label, 1)
        layout.addWidget(self.count_label)
        return bar

    def _set_status(self, message): #vers 1
        self.status_label.setText(message)

    def _log(self, message): #vers 1
        """Log tab line with the time."""
        self.log_view.appendPlainText(f"{datetime.now():%H:%M:%S}  {message}")

    def _setup_hotkeys(self): #vers 1
        """Named hotkey_* shortcuts for the bindings editor."""
        for name, key, slot in (("scan", "F5", self._scan), ("start", "Ctrl+Return", self._start_queue),
                                ("queue", "Ctrl+D", self._queue_selected),
                                ("find", "Ctrl+F", self.search_box.setFocus),
                                ("fit", "Ctrl+0", self.preview_widget.fit)):
            shortcut = QShortcut(QKeySequence(key), self)
            shortcut.activated.connect(slot)
            setattr(self, f"hotkey_{name}", shortcut)
