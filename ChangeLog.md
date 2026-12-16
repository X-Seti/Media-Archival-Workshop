#this belongs in root /ChangeLog.md - Version: 2

- Dec 16 2026 - Renamed from MediaArc to Media Archival Workshop; settings and database unchanged.
- Dec 16 2026 - First version: scan, encode queue, checked copy, source / output compare, export / import over SSH.
- Dec 16 2026 - Built from Auto-Handbrake, Ssh_sync and the Pi Drives / relay scripts, on the COL Workshop layout.
- Dec 16 2026 - Auto-Handbrake bugs not carried over: re-encoding its own output, user presets not found, MKV saved as .m4v, overwriting.
- TODO - Metadata stripping and filename cleaning from BashMediaConv.
- TODO - Encoding with ffmpeg when HandBrakeCLI is missing (hb-ffmpeg-conv), Rockchip encoding on the Pi.
- TODO - Scheduled scan and encode (Auto-Handbrake cron).
