import stat
from types import SimpleNamespace

import pytest

from pathedit.shell import (
    INTEGRATION_END,
    INTEGRATION_START,
    PERSISTENT_END,
    PERSISTENT_START,
    default_rc_file,
    detect_shell,
    persistent_block,
    safe_update_file,
    shell_function,
    update_managed_block,
)


def test_managed_block_install_update_remove_and_idempotence():
    original = "export EDITOR=vi\n"
    block = f"{INTEGRATION_START}\npathedit() {{ :; }}\n{INTEGRATION_END}"
    once = update_managed_block(original, INTEGRATION_START, INTEGRATION_END, block)
    assert once.startswith(original)
    assert update_managed_block(once, INTEGRATION_START, INTEGRATION_END, block) == once
    assert update_managed_block(once, INTEGRATION_START, INTEGRATION_END, None) == original


def test_malformed_managed_markers_are_rejected():
    with pytest.raises(ValueError):
        update_managed_block(f"{INTEGRATION_START}\n", INTEGRATION_START, INTEGRATION_END, "x")
    with pytest.raises(ValueError):
        update_managed_block(
            f"{INTEGRATION_END}\n{INTEGRATION_START}", INTEGRATION_START, INTEGRATION_END, "x"
        )


def test_shell_function_quotes_executable_without_eval():
    block = shell_function("bash", "/tmp/space dir/pathedit", "/tmp/space dir/.bashrc")
    assert "'/tmp/space dir/pathedit'" in block
    assert "eval" not in block
    assert "PATHEDIT_SHELL_INTEGRATION=bash" in block
    assert "list|check)" in block
    assert "init|uninstall)" in block
    assert '" --help "' in block
    assert "_pathedit_rc_file='/tmp/space dir/.bashrc'" in block


def test_persistent_block_quotes_values():
    block = persistent_block("/bin:/tmp/it's here")
    assert block.startswith(PERSISTENT_START)
    assert block.endswith(PERSISTENT_END)
    assert "'" in block


def test_default_rc_paths_respect_zdotdir_and_custom_home():
    assert str(default_rc_file("zsh", {"HOME": "/home/u", "ZDOTDIR": "/cfg"})) == "/cfg/.zshrc"
    assert str(default_rc_file("bash", {"HOME": "/home/u"})) == "/home/u/.bashrc"


def test_shell_detection_uses_running_parent_not_login_shell(monkeypatch):
    import pathedit.shell as shell_module

    monkeypatch.setenv("SHELL", "/bin/zsh")
    monkeypatch.setattr(
        shell_module.subprocess,
        "run",
        lambda *args, **kwargs: SimpleNamespace(returncode=0, stdout="bash\n"),
    )
    assert detect_shell() == "bash"


def test_atomic_update_preserves_unrelated_content_and_mode(tmp_path):
    config = tmp_path / ".bashrc"
    config.write_text("export EDITOR=vi\n", encoding="utf-8")
    config.chmod(0o640)
    block = f"{INTEGRATION_START}\nx\n{INTEGRATION_END}"
    assert safe_update_file(
        config, lambda text: update_managed_block(text, INTEGRATION_START, INTEGRATION_END, block)
    )
    assert config.read_text(encoding="utf-8").startswith("export EDITOR=vi\n")
    assert stat.S_IMODE(config.stat().st_mode) == 0o640
    assert list(tmp_path.iterdir()) == [config]


def test_refuses_symlink_config(tmp_path):
    actual = tmp_path / "actual"
    actual.write_text("x", encoding="utf-8")
    link = tmp_path / "link"
    link.symlink_to(actual)
    with pytest.raises(ValueError):
        safe_update_file(link, lambda text: text + "y")


def test_create_requires_permission_and_uses_private_mode(tmp_path):
    config = tmp_path / ".zshrc"
    with pytest.raises(FileNotFoundError):
        safe_update_file(config, lambda text: text + "x")
    safe_update_file(config, lambda text: text + "x", create=True)
    assert stat.S_IMODE(config.stat().st_mode) == 0o600


def test_read_only_configuration_is_refused(tmp_path):
    config = tmp_path / ".bashrc"
    config.write_text("export EDITOR=vi\n", encoding="utf-8")
    config.chmod(0o444)
    with pytest.raises(PermissionError, match="read-only"):
        safe_update_file(config, lambda text: text + "managed\n")


def test_concurrent_config_change_is_detected(tmp_path):
    config = tmp_path / ".bashrc"
    config.write_text("original\n", encoding="utf-8")

    def concurrent_write(text):
        config.write_text("concurrent\n", encoding="utf-8")
        return text + "managed\n"

    with pytest.raises(RuntimeError, match="changed during update"):
        safe_update_file(config, concurrent_write)
    assert config.read_text(encoding="utf-8") == "concurrent\n"
    assert list(tmp_path.iterdir()) == [config]
