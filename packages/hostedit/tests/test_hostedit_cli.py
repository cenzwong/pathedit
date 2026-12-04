import json

from hostedit_cli import cli
from hostedit_cli.model import HostEntry, HostsDocument


def test_list_json_shows_duplicate_names_and_searches_temp_file(tmp_path, capsys) -> None:
    hosts_file = tmp_path / "hosts"
    hosts_file.write_text(
        "192.0.2.1 example.test alias # first\n"
        "2001:db8::1 EXAMPLE.TEST other # second\n"
        "# unrelated\n",
        encoding="utf-8",
    )

    status = cli.main(["--file", str(hosts_file), "list", "--search", "example", "--json"])

    rows = json.loads(capsys.readouterr().out)
    assert status == 0
    assert [row["line"] for row in rows] == [1, 2]
    assert rows[0]["duplicate_names"] == ["example.test"]
    assert rows[1]["duplicate_names"] == ["EXAMPLE.TEST"]


def test_cancelled_confirmation_leaves_hosts_file_unchanged(tmp_path, monkeypatch, capsys) -> None:
    hosts_file = tmp_path / "hosts"
    original = b"127.0.0.1 localhost\n"
    hosts_file.write_bytes(original)
    proposed = HostsDocument.from_bytes(original)
    proposed.add_entry(HostEntry("192.0.2.1", ("example.test",)))
    monkeypatch.setattr(cli, "edit", lambda _document: proposed)
    monkeypatch.setattr(cli, "_confirm", lambda _message: False)

    status = cli.main(["--file", str(hosts_file), "edit"])

    assert status == cli.EXIT_CANCELLED
    assert hosts_file.read_bytes() == original
    assert "Cancelled" in capsys.readouterr().err


def test_confirmed_change_writes_only_the_selected_proposal(tmp_path, monkeypatch, capsys) -> None:
    hosts_file = tmp_path / "hosts"
    original = b"127.0.0.1 localhost\n# keep\n"
    hosts_file.write_bytes(original)
    proposed = HostsDocument.from_bytes(original)
    proposed.add_entry(HostEntry("192.0.2.1", ("example.test",)))
    confirmations = []
    monkeypatch.setattr(cli, "edit", lambda _document: proposed)
    monkeypatch.setattr(cli, "_confirm", lambda message: confirmations.append(message) or True)

    status = cli.main(["--file", str(hosts_file), "edit"])

    assert status == 0
    assert hosts_file.read_bytes() == b"127.0.0.1 localhost\n# keep\n192.0.2.1 example.test\n"
    assert confirmations == ["Apply this complete hosts-file change?"]
    preview = capsys.readouterr().err
    assert "# keep" in preview
    assert "192.0.2.1 example.test" in preview


def test_concurrent_update_after_preview_is_not_overwritten(tmp_path, monkeypatch, capsys) -> None:
    hosts_file = tmp_path / "hosts"
    original = b"127.0.0.1 localhost\n"
    external = b"192.0.2.1 external\n"
    hosts_file.write_bytes(original)
    proposed = HostsDocument.from_bytes(original)
    proposed.add_entry(HostEntry("198.51.100.1", ("proposed",)))
    monkeypatch.setattr(cli, "edit", lambda _document: proposed)
    monkeypatch.setattr(cli, "_confirm", lambda _message: True)

    real_safe_write = cli.safe_write_hosts_file

    def race(path, expected, content):
        hosts_file.write_bytes(external)
        return real_safe_write(path, expected, content)

    monkeypatch.setattr(cli, "safe_write_hosts_file", race)

    status = cli.main(["--file", str(hosts_file), "edit"])

    assert status == cli.EXIT_FAILURE
    assert hosts_file.read_bytes() == external
    assert "changed after it was read" in capsys.readouterr().err
