#!/usr/bin/env python3
#this belongs in apps/core/media_transfer.py - Version: 2
# X-Seti - December16 2026 - Media Archival Workshop - File transfer

"""
Transfer - checked copies to media drives, and export / import over SSH.
SSH part based on Ssh_sync apps/core/sshsync_core.py.
"""

##Methods list -
# build_ssh_command
# copy_checked
# fetch_files
# finished_files
# hash_file
# open_for_writing
# remote_finished_files
# _rsync
# send_files
# _ssh
# test_ssh_connection
# TransferError
# TransferStopped

import hashlib
import os
import shlex
import shutil
import subprocess
import time
from pathlib import Path

PARTIAL_DIR = ".media-archival-partial"
_CHUNK = 4 * 1024 * 1024


class TransferError(Exception): #vers 1
    """Copy failed; the message is shown to the user."""


class TransferStopped(Exception): #vers 1
    """Stopped by the user."""


def hash_file(path, stop=lambda: False) -> str: #vers 1
    """SHA-256 of a file."""
    digest = hashlib.sha256()
    with open(path, "rb") as f:
        while chunk := f.read(_CHUNK):
            if stop():
                raise TransferStopped()
            digest.update(chunk)
    return digest.hexdigest()


def copy_checked(source, target, progress=lambda pct: None, stop=lambda: False) -> str: #vers 1
    """Copy to a hidden part file, verify, then rename. Never overwrites."""
    source, target = Path(source), Path(target)
    if not target.parent.is_dir():                  # never recreate an unmounted path
        raise TransferError(f"Folder is not available: {target.parent}")
    if target.exists():
        raise TransferError(f"Already exists: {target.name}")
    size = source.stat().st_size
    if shutil.disk_usage(target.parent).free < size:
        raise TransferError(f"Not enough space in {target.parent}")
    part = target.with_name(f".{target.name}.part")
    digest, done = hashlib.sha256(), 0
    try:
        with open(source, "rb") as src, open(part, "wb") as dst:
            while chunk := src.read(_CHUNK):
                if stop():
                    raise TransferStopped()
                dst.write(chunk)
                digest.update(chunk)
                done += len(chunk)
                progress(done * 100 / max(size, 1))
            dst.flush()
            os.fsync(dst.fileno())
            os.posix_fadvise(dst.fileno(), 0, 0, os.POSIX_FADV_DONTNEED)   # re-read for real
        if part.stat().st_size != size or hash_file(part, stop) != digest.hexdigest():
            raise TransferError("The copy does not match the original")
        if target.exists():
            raise TransferError(f"Already exists: {target.name}")
        part.rename(target)
    except OSError as e:
        raise TransferError(f"Copy failed: {e}") from e
    finally:
        try:
            part.unlink(missing_ok=True)
        except OSError:                             # drive dropped; part stays hidden
            pass
    return digest.hexdigest()


def open_for_writing(folder) -> set: #vers 1
    """Files under folder that a program of yours is writing."""
    folder, busy = str(Path(folder).resolve()) + os.sep, set()
    for fd in Path("/proc").glob("[0-9]*/fd/*"):
        try:
            name = os.readlink(fd)
            if name.startswith(folder):
                flags = (fd.parent.parent / "fdinfo" / fd.name).read_text()
                if int(flags.split("flags:")[1].split()[0], 8) & (os.O_WRONLY | os.O_RDWR):
                    busy.add(name)
        except (OSError, IndexError, ValueError):   # process ended, or not ours
            continue
    return busy


def finished_files(folder, min_age) -> tuple: #vers 1
    """(finished relative paths, busy count) in a local folder."""
    folder = Path(folder).expanduser()
    busy, ready, waiting = open_for_writing(folder), [], 0
    for path in sorted(p for p in folder.rglob("*") if p.is_file() and not p.is_symlink()):
        if any(part.startswith(".") for part in path.relative_to(folder).parts):
            continue
        if str(path.resolve()) in busy or time.time() - path.stat().st_mtime < min_age:
            waiting += 1
        else:
            ready.append(str(path.relative_to(folder)))
    return ready, waiting


def build_ssh_command(port=0, key="") -> list: #vers 1
    """ssh with keys only; the host may be a ~/.ssh/config alias."""
    command = ["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=10"]
    if port:
        command += ["-p", str(port)]
    if key:
        command += ["-i", str(Path(key).expanduser()), "-o", "IdentitiesOnly=yes"]
    return command


def _ssh(host, ssh, script) -> str: #vers 1
    """Run a script on the other machine; returns its output."""
    if not host or host.startswith("-"):
        raise TransferError("Set the SSH host in Settings > Transfer first")
    out = subprocess.run([*ssh, host, script], capture_output=True, text=True,
                         errors="surrogateescape", stdin=subprocess.DEVNULL, timeout=60)
    if out.returncode:
        raise TransferError(out.stderr.strip() or f"ssh failed (exit {out.returncode})")
    return out.stdout


def test_ssh_connection(host, port=0, key="") -> str: #vers 1
    """Other machine's name, or raises."""
    return _ssh(host, build_ssh_command(port, key), "uname -n").strip()


def remote_finished_files(host, ssh, folder, min_age) -> list: #vers 1
    """Files in the remote folder unchanged for min_age seconds."""
    script = (f"cd {shlex.quote(folder)} && find . -type f -not -path '*/.*' "
              f"-not -newermt \"@$(($(date +%s)-{int(min_age)}))\" -printf '%P\\0'")
    return [name for name in _ssh(host, ssh, script).split("\0") if name]


def _rsync(ssh, files, source, target) -> list: #vers 1
    """Move the named files; each source is removed once copied."""
    command = ["rsync", "-a", "--from0", "--files-from=-", "--remove-source-files",
               "--backup", f"--partial-dir={PARTIAL_DIR}", "--out-format=%n",
               "-e", shlex.join(ssh), source, target]
    out = subprocess.run(command, input="\0".join(files), capture_output=True, text=True,
                         errors="surrogateescape")
    if out.returncode:
        raise TransferError(out.stderr.strip() or f"rsync failed (exit {out.returncode})")
    return [ln for ln in out.stdout.splitlines() if ln and not ln.endswith("/")]


def send_files(host, ssh, local_dir, remote_dir, files) -> list: #vers 1
    """Local export to the other machine's import."""
    _ssh(host, ssh, f"mkdir -p {shlex.quote(remote_dir)}")
    return _rsync(ssh, files, f"{Path(local_dir).expanduser()}/", f"{host}:{remote_dir}/")


def fetch_files(host, ssh, remote_dir, local_dir, files) -> list: #vers 1
    """Other machine's export to the local import."""
    local = Path(local_dir).expanduser()
    local.mkdir(parents=True, exist_ok=True)
    return _rsync(ssh, files, f"{host}:{remote_dir}/", f"{local}/")
