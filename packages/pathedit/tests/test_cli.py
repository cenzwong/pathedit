import json
import os

from pathedit.cli import main


def test_list_json(monkeypatch, capsys):
    monkeypatch.setenv("PATH", "/missing-one:/missing-two")
    assert main(["list", "--json"]) == 0
    rows = json.loads(capsys.readouterr().out)
    assert [row["path"] for row in rows] == ["/missing-one", "/missing-two"]


def test_noninteractive_mutation_requires_integration(monkeypatch, capsys):
    monkeypatch.setenv("PATH", "/bin")
    monkeypatch.delenv("PATHEDIT_SHELL_INTEGRATION", raising=False)
    assert (
        main(
            [
                "add",
                "/new",
            ]
        )
        == 1
    )
    assert "cannot update the parent shell" in capsys.readouterr().err


def test_add_emit_path(monkeypatch, capfd):
    monkeypatch.setenv("PATH", "/bin")
    assert main(["--emit-path", "add", "/new dir"]) == 0
    captured = capfd.readouterr()
    assert captured.out.strip() == os.pathsep.join(["/bin", "/new dir"])
    assert captured.err == ""


def test_check_json(monkeypatch, capsys):
    monkeypatch.setenv("PATH", "relative:")
    assert main(["check", "--json"]) == 1
    assert [item["status"] for item in json.loads(capsys.readouterr().out)] == ["RELATIVE", "EMPTY"]


def test_preview_shows_added_path_on_stderr(capsys):
    from pathedit.cli import _show_path_preview

    _show_path_preview("/bin", "/bin:/new dir")
    assert "+/new dir" in capsys.readouterr().err
