# Media Archival Workshop
Tool for media archival and preservation

X-Seti - December 2026 - Build 1

Finds videos on your drives, encodes them with HandBrake, checks the result and copies it
back beside the original. Originals are never changed or deleted.

## Run

```
sudo pacman -S --needed python-pyqt6 handbrake-cli ffmpeg rsync openssh     # Arch / Garuda
python3 launch.py
```

## Use

1. Add a location, then Scan.
2. Pick an encode mode: HandBrake preset, or AV1 (hardware).
3. Queue Selected or Queue All New, then Start.
4. Click a finished file and drag the divider to compare source and output.

## Notes

- AV1 keeps the preset's size, audio and filters; only the video encoder changes.
- AV1 (hardware) shows only when HandBrakeCLI reports a hardware AV1 encoder.
- Your presets are listed first. Import / Export on the Encode ribbon take HandBrake .json files,
  or your whole collection from HandBrake. Imports are kept in `~/.local/share/media_archival/presets`.
- Encodes are made in a local work folder, then copied as a hidden file, verified (SHA-256) and renamed.
- If the drive drops during the copy, the encode is kept. Queue the file again to repeat only the copy.
- Existing files are never overwritten; that file is marked Skipped.
- Transfer tab: moves finished files between export / import folders on two machines over SSH.

## Settings

- Settings button: encoding, scanning and transfer. Saved in `~/.config/imgfactory/media_archival.json`.
- Cog button: App Settings System (themes, fonts).
- `App_name` in `apps/app_info.py` sets the title everywhere.

## Shared files

Files in `apps/` that are not named `media_*` are copies from IMG Factory 1.6, which is the master.
Newer here until copied back: `app_settings_system.py` v108, `appsys_ui_func.py` v15, `yellow_theme_light.json`.

## Tests

```
python3 -m pytest tests
```
