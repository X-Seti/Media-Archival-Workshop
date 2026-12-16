#!/usr/bin/env python3
#this belongs in tests/test_core.py - Version: 4
# X-Seti - December16 2026 - Media Archival Workshop - Core tests

"""
Core tests - real HandBrakeCLI, ffmpeg and file copies. Run: python3 -m pytest tests
"""

##Methods list -
# add_job
# make_video
# rig
# test_av1_document
# test_copy_never_overwrites
# test_existing_output_is_skipped
# test_finished_files_ignores_open_file
# test_interrupted_copy_keeps_encode
# test_outputs_are_not_encoded_again
# test_short_output_is_rejected
# test_stop_requeues
# test_user_preset_and_container

import json
import os
import subprocess
import sys
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from apps.core import media_encoder as enc
from apps.core import media_jobs, media_transfer
from apps.core.media_config import MediaConfig
from apps.core.media_database import MediaDatabase
from apps.core.media_jobs import JobRunner
from apps.core.media_presets import load_user_presets
from apps.core.media_scanner import scan_locations

USER_PRESET = "5. Fast H.265 1080p30 A-Passtru-19:6 (modified)"


def make_video(path, seconds=3): #vers 1
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"testsrc2=s=320x180:d={seconds}",
                    "-f", "lavfi", "-i", f"sine=d={seconds}", "-c:v", "libx264", "-c:a", "aac", str(path)],
                   check=True)


@pytest.fixture
def rig(tmp_path): #vers 1
    """Library folder, database and runner."""
    class Rig: #vers 1
        lib = tmp_path / "Other Media"
        cfg = MediaConfig(tmp_path / "cfg.json")
        db = MediaDatabase(tmp_path / "m.db")
        stopping = False
        events = []

        def scan(self, stable=0): #vers 1
            return scan_locations([{"name": "lib", "path": str(self.lib)}], self.db, 0, stable)
    r = Rig()
    r.lib.mkdir()
    r.run = JobRunner(r.db, r.cfg, load_user_presets(ROOT / "tests" / "presets"), tmp_path / "work",
                      lambda *a: r.events.append(a), lambda: r.stopping)
    return r


def add_job(rig, path, preset="Very Fast 480p30", mode="preset", encoder="", quality=0): #vers 1
    rig.scan()
    assert rig.db.queue(path, mode, preset, encoder, quality)


def test_user_preset_and_container(rig): #vers 1
    src = rig.lib / "it's a film (1999) & more.avi"
    make_video(src)
    before = src.read_bytes()
    add_job(rig, src, USER_PRESET)
    assert rig.run.run_next()[1] == "DONE"
    out = src.with_suffix(".mkv")                   # this preset makes mkv
    assert enc.probe(out)["codec"] == "hevc"
    assert b"matroska" in out.read_bytes()[:64]
    assert src.read_bytes() == before
    row = rig.db.get(src)
    assert row["sha256"] == media_transfer.hash_file(out)
    assert any(e[1] == "ENCODING" for e in rig.events)
    assert sorted(os.listdir(rig.lib)) == sorted([src.name, out.name])


def test_outputs_are_not_encoded_again(rig): #vers 1
    src = rig.lib / "film.mkv"
    make_video(src)
    add_job(rig, src)
    assert rig.run.run_next()[1] == "DONE"
    again = rig.scan()
    assert (again["new"], again["outputs"]) == (0, 1)
    assert [r["path"] for r in rig.db.rows()] == [str(src)]


def test_existing_output_is_skipped(rig): #vers 1
    src, old = rig.lib / "film.mkv", rig.lib / "film.m4v"
    make_video(src)
    old.write_bytes(b"precious")
    add_job(rig, src)
    assert rig.run.run_next()[1] == "SKIPPED"
    assert old.read_bytes() == b"precious"


def test_interrupted_copy_keeps_encode(rig, monkeypatch): #vers 1
    src = rig.lib / "film.mkv"
    make_video(src)
    add_job(rig, src)
    real = media_jobs.copy_checked

    def dropped(*a): #vers 1
        raise media_transfer.TransferError("drive dropped")
    monkeypatch.setattr(media_jobs, "copy_checked", dropped)
    assert rig.run.run_next()[1] == "COPY_FAILED"
    monkeypatch.setattr(media_jobs, "copy_checked", real)
    monkeypatch.setattr(enc, "encode", lambda *a: pytest.fail("encoded twice"))
    assert rig.db.queue(src, "preset", "Very Fast 480p30", "", 0)
    assert rig.run.run_next()[1] == "DONE"
    assert not list((rig.run.work_dir).iterdir())


def test_short_output_is_rejected(rig, monkeypatch, tmp_path): #vers 1
    src, short = rig.lib / "film.mkv", tmp_path / "short.mkv"
    make_video(src, 12)
    make_video(short, 2)
    add_job(rig, src)
    monkeypatch.setattr(enc, "encode", lambda cli, s, out, *a: Path(out).write_bytes(short.read_bytes()))
    path, status, message = rig.run.run_next()
    assert status == "FAILED" and "Length differs" in message
    assert os.listdir(rig.lib) == ["film.mkv"]


def test_stop_requeues(rig): #vers 1
    src = rig.lib / "film.mkv"
    make_video(src)
    add_job(rig, src)
    rig.stopping = True
    assert rig.run.run_next()[1] == "QUEUED"
    assert os.listdir(rig.lib) == ["film.mkv"]


def test_av1_document(rig, monkeypatch): #vers 1
    doc = load_user_presets(ROOT / "tests" / "presets")[USER_PRESET]
    av1 = enc.make_av1_document(doc, "nvenc_av1", 30)["PresetList"][0]
    assert (av1["VideoEncoder"], av1["VideoQualitySlider"], av1["PictureWidth"]) == ("nvenc_av1", 30.0, 1280)
    assert doc["PresetList"][0]["VideoEncoder"] == "x265"
    monkeypatch.setitem(enc.AV1_HARDWARE, "svt_av1", ("software, test only", "10"))
    src = rig.lib / "film.avi"
    make_video(src)
    add_job(rig, src, USER_PRESET, "av1", "svt_av1", 35)
    assert rig.run.run_next()[1] == "DONE"
    assert enc.probe(src.with_suffix(".mkv"))["codec"] == "av1"
    other = rig.lib / "other.avi"
    make_video(other)
    add_job(rig, other, USER_PRESET, "av1", "nope_av1", 35)
    path, status, message = rig.run.run_next()
    assert status == "FAILED" and "cannot use nope_av1" in message


def test_copy_never_overwrites(tmp_path): #vers 1
    a, b = tmp_path / "a", tmp_path / "b"
    a.write_bytes(b"x" * 9_000_000)
    b.write_bytes(b"keep")
    with pytest.raises(media_transfer.TransferError):
        media_transfer.copy_checked(a, b)
    with pytest.raises(media_transfer.TransferError, match="not available"):
        media_transfer.copy_checked(a, tmp_path / "unmounted" / "b")
    assert b.read_bytes() == b"keep" and not (tmp_path / "unmounted").exists()


def test_finished_files_ignores_open_file(tmp_path): #vers 1
    for name in ("done.mkv", "busy.mkv"):
        (tmp_path / name).write_bytes(b"1")
        os.utime(tmp_path / name, (time.time() - 900,) * 2)
    with open(tmp_path / "busy.mkv", "r+b"):
        assert media_transfer.finished_files(tmp_path, 60) == (["done.mkv"], 1)
    assert len(media_transfer.finished_files(tmp_path, 60)[0]) == 2
