#!/usr/bin/env python3
#this belongs in tests/test_presets.py - Version: 3
# X-Seti - December16 2026 - Media Archival Workshop - Preset tests

"""
Preset tests - import, clashes and export, checked with real HandBrakeCLI.
"""

##Methods list -
# items
# make
# test_clash_choices
# test_export_works_in_handbrake
# test_handbrake_collection
# test_import_twice_adds_nothing
# test_preset_folder_is_complete
# test_sizes

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from apps.core import media_presets as mp

BUNDLED = sorted((ROOT / "tests" / "presets").glob("*.json"))


def make(name, quality=30, **extra): #vers 1
    """A real preset with a new name."""
    preset = json.loads(BUNDLED[0].read_text())["PresetList"][0]
    return {**preset, "PresetName": name, "VideoQualitySlider": quality, **extra}


def items(path): #vers 1
    return [(name, doc, Path(path).stem) for name, doc in mp.read_preset_file(path)]


def test_handbrake_collection(tmp_path): #vers 1
    """Nested folders are opened; HandBrake's built-ins are left out."""
    path = tmp_path / "presets.json"
    path.write_text(json.dumps({"VersionMajor": 59, "VersionMinor": 0, "VersionMicro": 0, "PresetList": [
        {"Folder": True, "PresetName": "General", "Type": 0, "ChildrenArray": [make("Official", Type=0)]},
        {"Folder": True, "PresetName": "Mine", "Type": 1, "ChildrenArray": [
            make("Film: 720p / AV1"), {"Folder": True, "PresetName": "TV", "ChildrenArray": [make("TV 576p")]}]}]}))
    found = items(path)
    assert [name for name, _doc, _stem in found] == ["Film: 720p / AV1", "TV 576p"]
    mp.save_imported(found, {}, tmp_path / "out")
    assert set(mp.load_user_presets(tmp_path / "out")) == {"Film: 720p / AV1", "TV 576p"}


def test_import_twice_adds_nothing(tmp_path): #vers 1
    have = {}
    for _ in range(2):
        for path in BUNDLED:
            have.update(mp.save_imported(items(path), have, tmp_path))
    assert len(list(tmp_path.iterdir())) == len(BUNDLED)
    assert mp.load_user_presets(tmp_path) == have


def test_clash_choices(tmp_path): #vers 1
    old = {"A": {"PresetList": [make("A", 20)]}}
    new = [("A", {"PresetList": [make("A", 40)]}, "my file")]
    assert mp.find_clashes(new, old) == ["A"] and mp.find_clashes(new, {}) == []
    assert mp.save_imported(new, old, tmp_path / "s", "skip") == {}
    assert list(mp.save_imported(new, old, tmp_path / "r", "replace")) == ["A"]
    both = mp.save_imported(new, old, tmp_path / "b", "both")
    assert list(both) == ["A - my file"]
    assert both["A - my file"]["PresetList"][0]["PresetName"] == "A - my file"
    assert mp.save_imported(new, {**old, **both}, tmp_path / "b", "both") == {}
    assert new[0][1]["PresetList"][0]["PresetName"] == "A"


def test_export_works_in_handbrake(tmp_path): #vers 1
    """HandBrakeCLI finds every exported preset; versions are not mixed."""
    docs = list(mp.load_user_presets(ROOT / "tests" / "presets").values())
    old = {"PresetList": [make("Old one")], "VersionMajor": 47, "VersionMinor": 0, "VersionMicro": 0}
    written = mp.export_presets([*docs, old], tmp_path / "mine.json")
    names = []
    for path in written:
        data = json.loads(path.read_text())
        for preset in data["PresetList"]:
            names.append(preset["PresetName"])
            out = tmp_path / "check.json"
            subprocess.run(["HandBrakeCLI", "--preset-import-file", str(path), "--preset", names[-1],
                            "--preset-export", "ok", "--preset-export-file", str(out)],
                           capture_output=True, check=True)
            assert out.exists(), names[-1]
            out.unlink()
    assert len(names) == len(docs) + 1 and len(written) >= 2
    assert all(len({v.get("VersionMajor") for v in [json.loads(p.read_text())]}) == 1 for p in written)


def test_sizes(): #vers 1
    assert mp.sibling_name("H.265 (NVEnc) 576p30 (QC36)", 1080) == "H.265 (NVEnc) 1080p30 (QC36)"
    assert mp.sibling_name("No size", 720) == ""
    assert sorted(["A 1080p30", "A 480p30", "A 720p30"], key=mp.sort_key) == ["A 480p30", "A 720p30", "A 1080p30"]


def test_preset_folder_is_complete(): #vers 1
    """File name, preset name and size agree; every preset has all four sizes."""
    found = mp.load_user_presets(ROOT / "presets")
    for path in (ROOT / "presets").glob("*.json"):
        assert [name for name, _doc in mp.read_preset_file(path)] == [path.stem]
    for name, doc in found.items():
        size = next(s for s in mp.SIZES if mp.sibling_name(name, s) == name)
        assert doc["PresetList"][0]["PictureHeight"] == size
        assert all(mp.sibling_name(name, s) in found for s in mp.SIZES)
