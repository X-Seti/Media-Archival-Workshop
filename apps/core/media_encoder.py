#!/usr/bin/env python3
#this belongs in apps/core/media_encoder.py - Version: 2
# X-Seti - December16 2026 - Media Archival Workshop - HandBrake encoder

"""
Encoder - HandBrakeCLI presets, hardware AV1 and output checks.
"""

##Methods list -
# builtin_presets
# check_duration
# encode
# EncodeError
# EncodeStopped
# list_encoders
# load_user_presets
# make_av1_document
# parse_progress
# preset_document
# probe
# _run
# _stop_watch
# target_path

import copy
import json
import re
import subprocess
import threading
import time
from collections import deque
from pathlib import Path

# HandBrake encoder name: (menu label, encoder speed preset)
AV1_HARDWARE = {
    "nvenc_av1":       ("AV1 NVENC", "medium"),
    "nvenc_av1_10bit": ("AV1 NVENC 10-bit", "medium"),
    "qsv_av1":         ("AV1 Intel QSV", "balanced"),
    "qsv_av1_10bit":   ("AV1 Intel QSV 10-bit", "balanced"),
    "vce_av1":         ("AV1 AMD VCE", "balanced"),
}
JOB_PRESET = "job"
_PROGRESS = re.compile(r"Encoding: task (\d+) of (\d+), ([\d.]+) %(?:.*?([\d.]+) fps, avg.*?ETA (\w+))?")


class EncodeError(Exception): #vers 1
    """Encode failed; the message is shown to the user."""


class EncodeStopped(Exception): #vers 1
    """Stopped by the user."""


def _run(command, timeout=60): #vers 1
    """Run and capture text output."""
    return subprocess.run(command, capture_output=True, text=True, errors="replace",
                          stdin=subprocess.DEVNULL, timeout=timeout)


def list_encoders(cli) -> list: #vers 1
    """Video encoders this HandBrakeCLI and machine can use."""
    text = _run([cli, "--help"]).stdout
    block = text.split("Select video encoder", 1)
    if len(block) < 2:
        return []
    names = []
    for line in block[1].splitlines()[1:]:
        word = line.strip()
        if not word or word.startswith("-") or " " in word:
            break
        names.append(word)
    return names


def builtin_presets(cli) -> list: #vers 1
    """HandBrake's own preset names (4-space lines of --preset-list)."""
    out = _run([cli, "--preset-list"])
    return [ln.strip() for ln in (out.stdout + out.stderr).splitlines()
            if re.match(r"    \S", ln)]


def load_user_presets(*folders) -> dict: #vers 1
    """Preset name: json document holding just that preset."""
    found = {}
    for folder in folders:
        for path in sorted(Path(folder).glob("*.json")):
            doc = json.loads(path.read_text(encoding="utf-8"))
            for preset in doc.get("PresetList", []):
                if preset.get("PresetName") and not preset.get("Folder"):
                    found[preset["PresetName"]] = {**doc, "PresetList": [preset]}
    return found


def preset_document(cli, name, user_presets, work_dir) -> dict: #vers 1
    """Preset json: the user's own, else exported from HandBrake."""
    if name in user_presets:
        return copy.deepcopy(user_presets[name])
    path = Path(work_dir) / "export.json"
    path.unlink(missing_ok=True)
    _run([cli, "--preset", name, "--preset-export", name, "--preset-export-file", str(path)])
    if not path.exists():
        raise EncodeError(f"HandBrake does not know the preset '{name}'")
    doc = json.loads(path.read_text(encoding="utf-8"))
    path.unlink()
    return doc


def make_av1_document(document, encoder, quality) -> dict: #vers 1
    """Same size, audio and filters; video encoder swapped to AV1."""
    doc = copy.deepcopy(document)
    doc["PresetList"][0].update({
        "VideoEncoder": encoder, "VideoPreset": AV1_HARDWARE[encoder][1],
        "VideoQualityType": 2, "VideoQualitySlider": float(quality),
        "VideoMultiPass": False, "VideoTurboMultiPass": False, "VideoOptionExtra": "",
        "VideoTune": "", "VideoProfile": "auto", "VideoLevel": "auto"})
    return doc


def target_path(source, document, mp4_extension=".m4v") -> Path: #vers 1
    """Output beside the source, named by the preset's real container."""
    source = Path(source)
    ext = {"av_mp4": mp4_extension, "av_mkv": ".mkv",
           "av_webm": ".webm"}[document["PresetList"][0]["FileFormat"]]
    target = source.with_suffix(ext)
    if target.name.lower() == source.name.lower():
        target = source.with_name(f"{source.stem} - converted{ext}")
    return target


def parse_progress(line): #vers 1
    """(percent of whole job, fps, eta) or None."""
    m = _PROGRESS.search(line)
    if not m:
        return None
    task, tasks, pct = int(m[1]), int(m[2]), float(m[3])
    return ((task - 1) * 100 + pct) / tasks, m[4] or "", m[5] or ""


def _stop_watch(proc, stop): #vers 1
    """End HandBrake on stop, even when it prints nothing."""
    while proc.poll() is None:
        if stop():
            proc.terminate()
            return
        time.sleep(0.2)


def encode(cli, source, output, document, progress, stop): #vers 1
    """Run HandBrakeCLI with the exact preset; raises on failure."""
    output = Path(output)
    doc = copy.deepcopy(document)
    doc["PresetList"][0]["PresetName"] = JOB_PRESET
    preset_file = output.with_suffix(".preset.json")
    preset_file.write_text(json.dumps(doc), encoding="utf-8")
    tail = deque(maxlen=30)
    proc = subprocess.Popen(
        [cli, "--preset-import-file", str(preset_file), "--preset", JOB_PRESET,
         "--input", str(source), "--output", str(output)],
        stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
        text=True, errors="replace")
    threading.Thread(target=_stop_watch, args=(proc, stop), daemon=True).start()
    try:
        for line in proc.stdout:
            state = parse_progress(line)
            if state:
                progress(*state)
            elif line.strip():
                tail.append(line.strip())
        code = proc.wait()
        if stop():
            raise EncodeStopped()
    finally:
        if proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(10)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()
        proc.stdout.close()
        preset_file.unlink(missing_ok=True)
    if code != 0 or not output.exists() or output.stat().st_size == 0:
        raise EncodeError(f"HandBrake failed (exit {code})\n" + "\n".join(list(tail)[-12:]))


def probe(path) -> dict: #vers 1
    """Duration, size, codec and audio tracks from ffprobe."""
    out = _run(["ffprobe", "-v", "error", "-show_format", "-show_streams", "-of", "json", str(path)])
    data = json.loads(out.stdout or "{}")
    streams = data.get("streams", [])
    video = next((s for s in streams if s.get("codec_type") == "video"
                  and not s.get("disposition", {}).get("attached_pic")), {})
    fmt = data.get("format", {})
    return {"duration": float(fmt.get("duration") or 0), "codec": video.get("codec_name", ""),
            "width": video.get("width", 0), "height": video.get("height", 0),
            "audio": sum(s.get("codec_type") == "audio" for s in streams),
            "size": int(fmt.get("size") or 0)}


def check_duration(source, output): #vers 1
    """Catch cut-short encodes, e.g. the source drive dropped."""
    a, b = probe(source), probe(output)
    if not b["codec"]:
        raise EncodeError("The encoded file has no readable video")
    if a["duration"] and abs(a["duration"] - b["duration"]) > max(2.0, a["duration"] * 0.01):
        raise EncodeError(f"Length differs: source {a['duration']:.0f}s, output {b['duration']:.0f}s")
