import shlex
import stat
from pathlib import Path
from types import SimpleNamespace

import pytest

from envedit_cli.shell import (
    INTEGRATION_END,
    INTEGRATION_START,
    default_rc_file,
    detect_shell,
    safe_update_file,
    shell_function,
    update_managed_block,
)


def test_managed_block_install_update_remove_and_idempotence():
    original = "export EDITOR=vi\n"
    block = shell_function("bash", "/tmp/env edit/envedit", "/tmp/env edit/.bashrc")
    once = update_managed_block(original, block)

    assert once.startswith(original)
    assert INTEGRATION_START in once and INTEGRATION_END in once
    assert update_managed_block(once, block) == once
    assert update_managed_block(once, None) == original


def test_shell_function_quotes_paths_and_uses_nul_safe_protocol_without_eval():
    block = shell_function("bash", "/tmp/it's here/envedit", "/tmp/it's here/.bashrc")

    assert shlex.quote("/tmp/it's here/envedit") in block
    assert "ENVEDIT_SHELL_INTEGRATION=bash" in block
    assert "read -r -d ''" in block
    assert "< <(" in block
    assert "eval" not in block
    assert INTEGRATION_START in block and INTEGRATION_END in block


def test_shell_function_emits_zsh_array_convention():
    block = shell_function("zsh", "/usr/bin/envedit", "/tmp/.zshrc")
    assert "emulate -L zsh" in block
    assert "unsetopt monitor" in block
    assert "__ENVEDIT_INTERNAL_I=1" in block
    assert "__ENVEDIT_INTERNAL_J>=1" in block


def test_invalid_shell_is_rejected():
    with pytest.raises(ValueError, match="Bash and Zsh"):
        shell_function("fish", "/usr/bin/envedit")


def test_managed_block_rejects_broken_or_duplicate_markers():
    with pytest.raises(ValueError):
        update_managed_block(f"{INTEGRATION_START}\n", "replacement")
    malformed = f"{INTEGRATION_START}\n{INTEGRATION_END}\n{INTEGRATION_START}\n{INTEGRATION_END}"
    with pytest.raises(ValueError):
        update_managed_block(malformed, "replacement")


def test_default_rc_paths_respect_home_and_zdotdir():
    assert default_rc_file("bash", {"HOME": "/home/test"}) == Path("/home/test/.bashrc")
    assert default_rc_file("zsh", {"HOME": "/home/test", "ZDOTDIR": "/config"}) == Path(
        "/config/.zshrc"
    )


def test_detect_shell_uses_running_parent(monkeypatch):
    monkeypatch.setenv("SHELL", "/bin/zsh")
    monkeypatch.setattr(
        "envedit_cli.shell.subprocess.run",
        lambda *args, **kwargs: SimpleNamespace(returncode=0, stdout="bash\n"),
    )
    assert detect_shell() == "bash"


def test_atomic_update_preserves_unrelated_text_and_mode(tmp_path):
    config = tmp_path / ".bashrc"
    config.write_text("export EDITOR=vi\n", encoding="utf-8")
    config.chmod(0o640)
    block = shell_function("bash", "/usr/bin/envedit", config)

    assert safe_update_file(config, lambda text: update_managed_block(text, block))
    assert config.read_text(encoding="utf-8").startswith("export EDITOR=vi\n")
    assert stat.S_IMODE(config.stat().st_mode) == 0o640
    assert list(tmp_path.iterdir()) == [config]
    assert not safe_update_file(config, lambda text: update_managed_block(text, block))


def test_create_is_private_and_requires_explicit_create(tmp_path):
    config = tmp_path / ".zshrc"
    with pytest.raises(FileNotFoundError):
        safe_update_file(config, lambda text: text + "managed\n")
    assert safe_update_file(config, lambda text: text + "managed\n", create=True)
    assert stat.S_IMODE(config.stat().st_mode) == 0o600


def test_refuses_symlinks_and_read_only_files(tmp_path):
    actual = tmp_path / "actual"
    actual.write_text("unrelated\n", encoding="utf-8")
    link = tmp_path / "link"
    link.symlink_to(actual)
    with pytest.raises(ValueError, match="symbolic-link"):
        safe_update_file(link, lambda text: text + "managed\n")

    actual.chmod(0o444)
    with pytest.raises(PermissionError, match="read-only"):
        safe_update_file(actual, lambda text: text + "managed\n")


def test_concurrent_file_change_is_detected_and_preserved(tmp_path):
    config = tmp_path / ".bashrc"
    config.write_text("original\n", encoding="utf-8")

    def concurrent_write(text):
        config.write_text("concurrent edit\n", encoding="utf-8")
        return text + "managed\n"

    with pytest.raises(RuntimeError, match="changed during update"):
        safe_update_file(config, concurrent_write)
    assert config.read_text(encoding="utf-8") == "concurrent edit\n"
    assert list(tmp_path.iterdir()) == [config]
