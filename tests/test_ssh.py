#!/usr/bin/env python3
#this belongs in tests/test_ssh.py - Version: 2
# X-Seti - December16 2026 - Media Archival Workshop - SSH transfer tests

"""
SSH tests - export / import through a private local sshd.
"""

##Methods list -
# server
# test_bad_host_is_reported
# test_both_directions

import getpass
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from apps.core import media_transfer as mt

SSHD = shutil.which("sshd") or "/usr/sbin/sshd"


@pytest.fixture
def server(tmp_path, monkeypatch): #vers 1
    """sshd on a spare port, own keys."""
    if not os.path.exists(SSHD):
        pytest.skip("no sshd")
    os.makedirs("/run/sshd", exist_ok=True) if os.geteuid() == 0 else None
    for name in ("host", "user"):
        subprocess.run(["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-f", str(tmp_path / name)], check=True)
    (tmp_path / "auth").write_text((tmp_path / "user.pub").read_text())
    (tmp_path / "conf").write_text(f"Port 22922\nListenAddress 127.0.0.1\nHostKey {tmp_path}/host\n"
                                   f"AuthorizedKeysFile {tmp_path}/auth\nStrictModes no\nPidFile none\n"
                                   "PermitRootLogin yes\nSubsystem sftp internal-sftp\n")
    proc = subprocess.Popen([SSHD, "-D", "-f", str(tmp_path / "conf")], stderr=subprocess.DEVNULL)
    time.sleep(1)
    ssh = mt.build_ssh_command(22922, str(tmp_path / "user")) + [
        "-o", f"UserKnownHostsFile={tmp_path}/known", "-o", "StrictHostKeyChecking=accept-new"]
    yield f"{getpass.getuser()}@127.0.0.1", ssh
    proc.terminate()
    proc.wait()


def test_both_directions(server, tmp_path): #vers 1
    host, ssh = server
    names = ["a film's (cut) $1.mkv", "sub dir/näme.mkv", "line\nbreak.mkv"]
    out, remote = tmp_path / "export", tmp_path / "remote import's"
    for n in names:
        (out / n).parent.mkdir(parents=True, exist_ok=True)
        (out / n).write_bytes(n.encode())
        os.utime(out / n, (1, 1))
    (out / "fresh.mkv").write_bytes(b"still being made")
    ready, busy = mt.finished_files(out, 60)
    assert sorted(ready) == sorted(names) and busy == 1
    remote.mkdir()
    (remote / names[0]).write_bytes(b"older file, same name")
    mt.send_files(host, ssh, out, str(remote), ready)
    assert all((remote / n).read_bytes() == n.encode() for n in names)
    assert (remote / (names[0] + "~")).read_bytes() == b"older file, same name"
    assert [p.name for p in out.rglob("*") if p.is_file()] == ["fresh.mkv"]
    (remote / "fresh2.mkv").write_bytes(b"new")
    for n in names:
        os.utime(remote / n, (1, 1))
    os.utime(remote / (names[0] + "~"))
    back = mt.remote_finished_files(host, ssh, str(remote), 60)
    assert sorted(back) == sorted(names)
    mt.fetch_files(host, ssh, str(remote), tmp_path / "import", back)
    assert all((tmp_path / "import" / n).read_bytes() == n.encode() for n in names)
    assert (remote / "fresh2.mkv").exists()


def test_bad_host_is_reported(server): #vers 1
    for host in ("", "-oProxyCommand=x"):
        with pytest.raises(mt.TransferError, match="Set the SSH host"):
            mt.test_ssh_connection(host)
    with pytest.raises(mt.TransferError):
        mt.test_ssh_connection("127.0.0.1", 1)
