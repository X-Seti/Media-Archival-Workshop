#!/usr/bin/env python3
#this belongs in apps/core/media_presets.py - Version: 2
# X-Seti - December16 2026 - Media Archival Workshop - HandBrake preset files

"""
Presets - read, import and export HandBrake preset json files.
"""

##Methods list -
# export_presets
# find_handbrake_presets
# find_clashes
# _flatten
# load_user_presets
# read_preset_file
# save_imported
# _same
# sibling_name
# sort_key
# _version

import copy
import hashlib
import json
import re
from pathlib import Path

SIZES = (480, 576, 720, 1080)
_SIZE = re.compile(r"(?<!\d)(?:480|576|720|1080)(?=p)")

# HandBrake's own saved presets: normal install, Flatpak
HANDBRAKE_FILES = ("~/.config/ghb/presets.json", "~/.var/app/fr.handbrake.ghb/config/ghb/presets.json")
_VERSION_KEYS = ("VersionMajor", "VersionMinor", "VersionMicro")


def _flatten(items) -> list: #vers 1
    """Presets out of HandBrake's nested folders."""
    found = []
    for item in items:
        if not isinstance(item, dict):
            continue
        if item.get("Folder"):
            found += _flatten(item.get("ChildrenArray", []))
        elif item.get("PresetName") and "VideoEncoder" in item:
            found.append(item)
    return found


def _version(doc) -> tuple: #vers 1
    """File version; HandBrake converts old presets by it."""
    return tuple(doc.get(key, 0) for key in _VERSION_KEYS)


def _same(a, b) -> bool: #vers 1
    """Same preset and file version."""
    return _version(a) == _version(b) and a["PresetList"] == b["PresetList"]


def read_preset_file(path) -> list: #vers 1
    """[(name, one-preset document)]; HandBrake's built-ins are left out."""
    doc = json.loads(Path(path).read_text(encoding="utf-8-sig"))
    if isinstance(doc, list):
        doc = {"PresetList": doc}
    elif isinstance(doc, dict) and "PresetList" not in doc:
        doc = {"PresetList": [doc]}
    if not isinstance(doc, dict):
        return []
    presets = _flatten(doc["PresetList"])
    own = [p for p in presets if p.get("Type") == 1]
    head = {key: doc[key] for key in _VERSION_KEYS if key in doc}
    return [(p["PresetName"], {"PresetList": [p], **head}) for p in own or presets]


def load_user_presets(*folders) -> dict: #vers 1
    """{name: document}; a later folder wins. Unreadable files are skipped."""
    found = {}
    for folder in folders:
        for path in sorted(Path(folder).glob("*.json")):
            try:
                found.update(read_preset_file(path))
            except (OSError, ValueError) as e:
                print(f"Preset file skipped: {path.name}: {e}")
    return found


def sibling_name(name, size) -> str: #vers 1
    """Same preset name at another size; "" when the name has no size."""
    return _SIZE.sub(str(size), name, count=1) if _SIZE.search(name) else ""


def sort_key(name) -> list: #vers 1
    """480p before 1080p."""
    return [(0, int(part), "") if part.isdigit() else (1, 0, part.lower())
            for part in re.split(r"(\d+)", name) if part]


def find_handbrake_presets() -> Path | None: #vers 1
    """HandBrake's own preset file, when it exists."""
    return next((p for p in (Path(f).expanduser() for f in HANDBRAKE_FILES) if p.is_file()), None)


def find_clashes(items, existing) -> list: #vers 1
    """Names that would replace a different preset; items = [(name, doc, file stem)]."""
    seen, clashes = dict(existing), []
    for name, doc, _stem in items:
        if name in seen and not _same(doc, seen[name]) and name not in clashes:
            clashes.append(name)
        seen.setdefault(name, doc)
    return clashes


def save_imported(items, existing, folder, on_clash="both") -> dict: #vers 1
    """Save presets one per file; on_clash: both | replace | skip. Returns the new ones."""
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    known, added = dict(existing), {}
    for name, doc, stem in items:
        if any(_same(doc, other) for other in known.values()):
            continue
        doc = copy.deepcopy(doc)
        if name in known and on_clash == "skip":
            continue
        if name in known and on_clash == "both":
            base = name if stem == name else f"{name} - {stem}"
            name, number = base, 2
            while name in known and not _same({**doc, "PresetList": [{**doc["PresetList"][0], "PresetName": name}]},
                                              known[name]):
                name, number = f"{base} ({number})", number + 1
            if name in known:                       # imported like this before
                continue
            doc["PresetList"][0]["PresetName"] = name
        tag = hashlib.sha1(name.encode()).hexdigest()[:6]
        safe = re.sub(r"[^\w .-]", "_", name)[:80].strip(" .")
        (folder / f"{safe} {tag}.json").write_text(json.dumps(doc, indent=4), encoding="utf-8")
        known[name] = added[name] = doc
    return added


def export_presets(documents, target) -> list: #vers 1
    """Write presets to one HandBrake file; one file per version if they differ."""
    groups = {}
    for doc in documents:
        groups.setdefault(_version(doc), []).append(doc)
    target, written = Path(target), []
    for version, docs in sorted(groups.items(), reverse=True):
        path = target if not written else target.with_name(f"{target.stem} v{version[0]}.{version[1]}{target.suffix}")
        head = {key: docs[0][key] for key in _VERSION_KEYS if key in docs[0]}
        path.write_text(json.dumps({"PresetList": [p for d in docs for p in d["PresetList"]], **head}, indent=4),
                        encoding="utf-8")
        written.append(path)
    return written
