#this belongs in root /ChangeLog.md - Version: 9

- Dec 16 2026 - Presets: both H.265 sets now quality 35 (QC35), were 32 and 36.
- Dec 16 2026 - Presets: AV1 NVENC, H.264, H.265 and H.265 NVENC at 480p, 576p, 720p, 1080p. Encode ribbon gets 480p / 576p / 720p / 1080p buttons.
- Dec 16 2026 - Tests use their own presets (tests/presets), so the presets folder can change freely.
- Dec 16 2026 - App Settings v109, now the same as IMG Factory: black buttons with transparency fixed, compact tool buttons.
- Dec 16 2026 - Settings window: grouped, help shown under each field, Browse buttons, link to App Settings.
- Dec 16 2026 - Import / export HandBrake presets: files, or the whole collection from HandBrake.
- Dec 16 2026 - Add / Remove moved into the Locations title bar, media tabs into the Media title bar.
- Dec 16 2026 - Launcher uses Qt Fusion style: Kvantum drew dark dialogs and checkboxes over light themes.
- Dec 16 2026 - App Settings v108: theme palette is put back when Plasma replaces it (dark dividers and buttons on light themes).
- Dec 16 2026 - App Settings v108: all buttons and menus use button_normal; splitters and dock dividers use splitter_color_background.
- Dec 16 2026 - App Settings v108: sliders, spin buttons and pressed tool buttons are themed. Yellow theme splitter colour fixed.
- Dec 16 2026 - Renamed from MediaArc to Media Archival Workshop; settings and database unchanged.
- Dec 16 2026 - First version: scan, encode queue, checked copy, source / output compare, export / import over SSH.
- Dec 16 2026 - Built from Auto-Handbrake, Ssh_sync and the Pi Drives / relay scripts, on the COL Workshop layout.
- Dec 16 2026 - Auto-Handbrake bugs not carried over: re-encoding its own output, user presets not found, MKV saved as .m4v, overwriting.
- TODO - Metadata stripping and filename cleaning from BashMediaConv.
- TODO - Encoding with ffmpeg when HandBrakeCLI is missing (hb-ffmpeg-conv), Rockchip encoding on the Pi.
- TODO - Scheduled scan and encode (Auto-Handbrake cron).
