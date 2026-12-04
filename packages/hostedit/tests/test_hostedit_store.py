import os
import stat

import pytest

from hostedit_cli.store import (
    ConcurrentUpdateError,
    read_hosts_file,
    read_hosts_snapshot,
    safe_write_hosts_file,
)


def _file(tmp_path, name: str = "hosts", content: bytes = b"127.0.0.1 localhost\n"):
    path = tmp_path / name
    path.write_bytes(content)
    path.chmod(0o640)
    return path


def test_read_and_atomic_update_preserve_owner_and_mode(tmp_path) -> None:
    path = _file(tmp_path)
    original_stat = path.stat()
    before = read_hosts_snapshot(path)
    assert read_hosts_file(path) == before.content

    assert safe_write_hosts_file(path, before, b"127.0.0.1 localhost local\n")

    updated_stat = path.stat()
    assert path.read_bytes() == b"127.0.0.1 localhost local\n"
    assert (updated_stat.st_uid, updated_stat.st_gid) == (
        original_stat.st_uid,
        original_stat.st_gid,
    )
    assert stat.S_IMODE(updated_stat.st_mode) == stat.S_IMODE(original_stat.st_mode)
    assert not list(tmp_path.glob(".hosts.hostedit-*"))


def test_unchanged_update_does_not_replace_file(tmp_path) -> None:
    path = _file(tmp_path)
    original_inode = path.stat().st_ino
    content = read_hosts_snapshot(path)

    assert not safe_write_hosts_file(path, content, content.content)
    assert path.stat().st_ino == original_inode


def test_stale_snapshot_is_rejected_without_overwriting_external_change(tmp_path) -> None:
    path = _file(tmp_path)
    before = read_hosts_snapshot(path)
    external_change = b"192.0.2.1 external\n"
    path.write_bytes(external_change)

    with pytest.raises(ConcurrentUpdateError):
        safe_write_hosts_file(path, before, b"198.51.100.1 proposed\n")

    assert path.read_bytes() == external_change


def test_metadata_change_after_preview_is_rejected(tmp_path) -> None:
    path = _file(tmp_path)
    before = read_hosts_snapshot(path)
    path.chmod(0o600)

    with pytest.raises(ConcurrentUpdateError):
        safe_write_hosts_file(path, before, b"192.0.2.1 proposed\n")

    assert path.read_bytes() == before.content
    assert stat.S_IMODE(path.stat().st_mode) == 0o600


def test_symbolic_link_target_is_refused(tmp_path) -> None:
    target = _file(tmp_path, "real-hosts")
    link = tmp_path / "hosts-link"
    link.symlink_to(target)

    with pytest.raises(ValueError, match="symbolic-link"):
        read_hosts_file(link)
    snapshot = read_hosts_snapshot(target)
    with pytest.raises(ValueError, match="symbolic-link"):
        safe_write_hosts_file(link, snapshot, b"changed")

    assert target.read_bytes() == b"127.0.0.1 localhost\n"


def test_multiple_hard_links_are_refused(tmp_path) -> None:
    path = _file(tmp_path)
    second_link = tmp_path / "other-name"
    os.link(path, second_link)

    with pytest.raises(ValueError, match="hard links"):
        read_hosts_file(path)


def test_read_only_file_is_not_replaced(tmp_path) -> None:
    path = _file(tmp_path)
    path.chmod(0o444)
    before = read_hosts_snapshot(path)

    with pytest.raises(PermissionError, match="no write permission bits"):
        safe_write_hosts_file(path, before, b"192.0.2.1 example\n")

    assert path.read_bytes() == before.content
