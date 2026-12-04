import json

from envedit_cli import cli
from envedit_cli.model import EnvironmentModel
from envedit_cli.shell import INTEGRATION_START


def test_list_json_masks_secret_values_and_preserves_empty(capsys, monkeypatch):
    monkeypatch.setattr(
        EnvironmentModel,
        "from_environment",
        classmethod(lambda cls: cls({"API_TOKEN": "sensitive", "EMPTY": "", "PLAIN": "ok"})),
    )

    assert cli.main(["list", "--json"]) == 0
    rows = json.loads(capsys.readouterr().out)
    assert rows == [
        {"name": "API_TOKEN", "value": "<redacted>", "redacted": True},
        {"name": "EMPTY", "value": "", "redacted": False},
        {"name": "PLAIN", "value": "ok", "redacted": False},
    ]


def test_show_secrets_requires_explicit_list_option(capsys, monkeypatch):
    monkeypatch.setattr(
        EnvironmentModel,
        "from_environment",
        classmethod(lambda cls: cls({"API_TOKEN": "sensitive"})),
    )

    assert cli.main(["list", "--show-secrets"]) == 0
    assert "API_TOKEN='sensitive'" in capsys.readouterr().out


def test_json_listing_escapes_non_utf8_environment_bytes(capsys, monkeypatch):
    monkeypatch.setattr(
        EnvironmentModel,
        "from_environment",
        classmethod(lambda cls: cls({"ODD_VALUE": "byte:\udcff"})),
    )

    assert cli.main(["list", "--json"]) == 0
    assert json.loads(capsys.readouterr().out)[0]["value"] == "byte:\udcff"


def test_internal_transport_requires_shell_integration(capsys, monkeypatch):
    monkeypatch.delenv("ENVEDIT_SHELL_INTEGRATION", raising=False)

    assert cli.main(["--emit-env"]) == cli.EXIT_CONFIG
    assert "needs the EnvEdit shell function" in capsys.readouterr().err


def test_direct_edit_command_does_not_emit_a_shell_transport(capsys, monkeypatch):
    monkeypatch.setenv("ENVEDIT_SHELL_INTEGRATION", "bash")

    assert cli.main(["edit"]) == cli.EXIT_CONFIG
    assert "through the installed shell function" in capsys.readouterr().err


def test_init_and_uninstall_only_modify_the_managed_block(tmp_path, capsys, monkeypatch):
    config = tmp_path / ".bashrc"
    config.write_text("export EDITOR=vi\n", encoding="utf-8")
    monkeypatch.setattr(cli, "find_executable", lambda: "/tmp/envedit")
    monkeypatch.setattr(cli, "_confirm", lambda prompt: True)

    args = cli.parser().parse_args(["init", "--shell", "bash", "--rc-file", str(config)])
    assert cli._init(args) == 0
    installed = config.read_text(encoding="utf-8")
    assert installed.startswith("export EDITOR=vi\n")
    assert INTEGRATION_START in installed

    args = cli.parser().parse_args(["uninstall", "--shell", "bash", "--rc-file", str(config)])
    assert cli._uninstall(args) == 0
    assert config.read_text(encoding="utf-8") == "export EDITOR=vi\n"
    assert "integration removed" in capsys.readouterr().out
