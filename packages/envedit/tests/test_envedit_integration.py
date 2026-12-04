"""Pseudo-terminal and shell coverage for the parent-shell transport."""

import base64
import errno
import os
import pty
import select
import shlex
import shutil
import subprocess
import sys
import time
from pathlib import Path

import pytest

from envedit_cli.shell import shell_function


def _launcher(tmp_path: Path) -> Path:
    launcher = tmp_path / "envedit-test-launcher"
    source_root = Path(__file__).parents[1] / "src"
    launcher.write_text(
        f"#!{sys.executable}\n"
        "import sys\n"
        "import os\n"
        "if os.environ.get('ENVEDIT_TRACE_ZSH') == '1':\n"
        "    import faulthandler\n"
        "    os.write(2, b'ENVEDIT_LAUNCHER_STARTED\\n')\n"
        "    faulthandler.dump_traceback_later(3)\n"
        f"sys.path.insert(0, {str(source_root)!r})\n"
        "from envedit_cli.cli import main\n"
        "status = main()\n"
        "if os.environ.get('ENVEDIT_TRACE_ZSH') == '1':\n"
        "    faulthandler.cancel_dump_traceback_later()\n"
        "raise SystemExit(status)\n",
        encoding="utf-8",
    )
    launcher.chmod(0o700)
    return launcher


def _read_until(master: int, output: bytearray, token: bytes, deadline: float) -> None:
    while token not in output and time.monotonic() < deadline:
        ready, _, _ = select.select([master], [], [], 0.2)
        if not ready:
            continue
        try:
            output.extend(os.read(master, 65536))
        except OSError as exc:
            if exc.errno == errno.EIO:
                break
            raise
    if token not in output:
        diagnostic = output.decode(errors="replace")
        if len(diagnostic) > 6000:
            diagnostic = diagnostic[-6000:]
        pytest.fail(
            f"did not see {token!r} before the terminal integration timeout; "
            f"terminal output tail was {diagnostic!r}"
        )


def _read_result(master: int, output: bytearray, deadline: float) -> bytes:
    marker = b"RESULT:"
    while time.monotonic() < deadline:
        start = output.rfind(marker)
        if start >= 0:
            end = output.find(b"\n", start + len(marker))
            if end >= 0:
                encoded = output[start + len(marker) : end].rstrip(b"\r")
                return base64.b64decode(encoded)
        ready, _, _ = select.select([master], [], [], 0.2)
        if ready:
            try:
                output.extend(os.read(master, 65536))
            except OSError as exc:
                if exc.errno != errno.EIO:
                    raise
                break
    pytest.fail("did not receive the shell result before the terminal integration timeout")


def _run_interactive_shell(
    shell: str, config: Path, env: dict[str, str], script: str, interaction
) -> bytes:
    executable = shutil.which(shell)
    if not executable:
        pytest.skip(f"{shell} is not installed")
    pid, master = pty.fork()
    if pid == 0:
        child_env = env.copy()
        child_env.update({"TERM": "xterm-256color", "PATH": "/usr/bin:/bin", "SHELL": executable})
        flags = ["--noprofile", "--norc", "-i"] if shell == "bash" else ["-f", "-i"]
        if shell == "zsh" and os.environ.get("ENVEDIT_TRACE_ZSH") == "1":
            flags.append("-x")
            child_env["ENVEDIT_TRACE_ZSH"] = "1"
        os.execve(executable, [executable, *flags, "-c", script], child_env)

    output = bytearray()
    deadline = time.monotonic() + 20
    try:
        interaction(master, output, deadline)
        return _read_result(master, output, deadline)
    finally:
        try:
            os.kill(pid, 9)
        except ProcessLookupError:
            pass
        os.close(master)


@pytest.mark.parametrize("shell", ["bash", "zsh"])
def test_interactive_editor_applies_multiline_value_to_current_shell(tmp_path, shell):
    if not shutil.which(shell):
        pytest.skip(f"{shell} is not installed")
    launcher = _launcher(tmp_path)
    config = tmp_path / "integration.rc"
    config.write_text(shell_function(shell, launcher, config) + "\n", encoding="utf-8")
    value = "  first line\n\tsecond line with 'quotes' $HOME;*\\  "
    script = (
        f"source {config}; envedit; printf 'RESULT:'; "
        "printf '%s' \"$EDIT_NEW\" | base64 | tr -d '\\n'; printf '\\n'"
    )

    def interaction(master, output, deadline):
        _read_until(master, output, b"EnvEdit", deadline)
        output.clear()
        os.write(master, b"a")
        _read_until(master, output, b"Variable name:", deadline)
        output.clear()
        os.write(master, b"EDIT_NEW\n")
        _read_until(master, output, b"Enter inserts a newline", deadline)
        output.clear()
        os.write(master, b"  first line\n\tsecond line with 'quotes' $HOME;*\\  \x1bOQ")
        _read_until(master, output, b"pending change(s)", deadline)
        output.clear()
        os.write(master, b"s")
        _read_until(master, output, b"Apply these changes to the current shell?", deadline)
        os.write(master, b"y\n")

    env = {"HOME": str(tmp_path), "PATH": "/usr/bin:/bin"}
    assert _run_interactive_shell(shell, config, env, script, interaction) == value.encode()


@pytest.mark.parametrize("shell", ["bash", "zsh"])
def test_cancelled_editor_leaves_parent_shell_unchanged(tmp_path, shell):
    if not shutil.which(shell):
        pytest.skip(f"{shell} is not installed")
    launcher = _launcher(tmp_path)
    config = tmp_path / "integration.rc"
    config.write_text(shell_function(shell, launcher, config) + "\n", encoding="utf-8")
    script = (
        f"source {config}; export EDIT_SAMPLE=unchanged; envedit; "
        "printf 'RESULT:'; printf '%s' \"$EDIT_SAMPLE\" | base64 | tr -d '\\n'; printf '\\n'"
    )

    def interaction(master, output, deadline):
        _read_until(master, output, b"EnvEdit", deadline)
        os.write(master, b"q")

    env = {"HOME": str(tmp_path), "PATH": "/usr/bin:/bin"}
    assert _run_interactive_shell(shell, config, env, script, interaction) == b"unchanged"


@pytest.mark.parametrize("shell", ["bash", "zsh"])
def test_secret_values_are_hidden_until_revealed_in_the_editor(tmp_path, shell):
    if not shutil.which(shell):
        pytest.skip(f"{shell} is not installed")
    launcher = _launcher(tmp_path)
    config = tmp_path / "integration.rc"
    config.write_text(shell_function(shell, launcher, config) + "\n", encoding="utf-8")
    script = (
        f"source {shlex.quote(str(config))}; export API_TOKEN=synthetic-secret-value; envedit; "
        "printf 'RESULT:'; printf '%s' \"${API_TOKEN+x}\" | base64 | tr -d '\\n'; printf '\\n'"
    )

    def interaction(master, output, deadline):
        _read_until(master, output, b"API_TOKEN=<redacted>", deadline)
        assert b"synthetic-secret-value" not in output
        output.clear()
        os.write(master, b"r")
        _read_until(master, output, b"synthetic-secret-value", deadline)
        output.clear()
        os.write(master, b"q")

    env = {"HOME": str(tmp_path), "PATH": "/usr/bin:/bin"}
    assert _run_interactive_shell(shell, config, env, script, interaction) == b"x"


@pytest.mark.parametrize("shell", ["bash", "zsh"])
def test_filter_and_edit_replace_a_value_in_the_current_shell(tmp_path, shell):
    if not shutil.which(shell):
        pytest.skip(f"{shell} is not installed")
    launcher = _launcher(tmp_path)
    config = tmp_path / "integration.rc"
    config.write_text(shell_function(shell, launcher, config) + "\n", encoding="utf-8")
    script = (
        f"source {shlex.quote(str(config))}; export EDIT_SAMPLE=old; envedit; "
        "printf 'RESULT:'; printf '%s' \"$EDIT_SAMPLE\" | base64 | tr -d '\\n'; printf '\\n'"
    )
    expected = "new value\nsecond line"

    def interaction(master, output, deadline):
        _read_until(master, output, b"EnvEdit", deadline)
        output.clear()
        os.write(master, b"/")
        _read_until(master, output, b"Filter variable names:", deadline)
        output.clear()
        os.write(master, b"EDIT_SAMPLE\n")
        _read_until(master, output, b"Filter updated.", deadline)
        output.clear()
        os.write(master, b"e")
        _read_until(master, output, b"Enter inserts a newline", deadline)
        output.clear()
        os.write(master, b"\x15new value\nsecond line\x1bOQ")
        _read_until(master, output, b"pending change(s)", deadline)
        output.clear()
        os.write(master, b"s")
        _read_until(master, output, b"Apply these changes to the current shell?", deadline)
        os.write(master, b"y\n")

    env = {"HOME": str(tmp_path), "PATH": "/usr/bin:/bin"}
    assert _run_interactive_shell(shell, config, env, script, interaction) == expected.encode()


@pytest.mark.parametrize("shell", ["bash", "zsh"])
def test_unset_removes_a_variable_from_the_current_shell(tmp_path, shell):
    if not shutil.which(shell):
        pytest.skip(f"{shell} is not installed")
    launcher = _launcher(tmp_path)
    config = tmp_path / "integration.rc"
    config.write_text(shell_function(shell, launcher, config) + "\n", encoding="utf-8")
    script = (
        f"source {shlex.quote(str(config))}; export EDIT_SAMPLE=old; envedit; "
        'state=set; if [ "${EDIT_SAMPLE+x}" != x ]; then state=unset; fi; '
        "printf 'RESULT:'; printf '%s' \"$state\" | base64 | tr -d '\\n'; printf '\\n'"
    )

    def interaction(master, output, deadline):
        _read_until(master, output, b"EnvEdit", deadline)
        output.clear()
        os.write(master, b"/")
        _read_until(master, output, b"Filter variable names:", deadline)
        output.clear()
        os.write(master, b"EDIT_SAMPLE\n")
        _read_until(master, output, b"Filter updated.", deadline)
        output.clear()
        os.write(master, b"u")
        _read_until(master, output, b"Unset EDIT_SAMPLE?", deadline)
        os.write(master, b"y")
        _read_until(master, output, b"Unset variable.", deadline)
        os.write(master, b"s")
        _read_until(master, output, b"Apply these changes to the current shell?", deadline)
        os.write(master, b"y\n")

    env = {"HOME": str(tmp_path), "PATH": "/usr/bin:/bin"}
    assert _run_interactive_shell(shell, config, env, script, interaction) == b"unset"


@pytest.mark.parametrize("shell", ["bash", "zsh"])
def test_shell_rejects_incomplete_transport_without_applying_changes(tmp_path, shell):
    if not shutil.which(shell):
        pytest.skip(f"{shell} is not installed")
    launcher = tmp_path / "bad-transport"
    launcher.write_text(
        f"#!{sys.executable}\nimport sys\n"
        "sys.stdout.buffer.write(b'ENVEDIT/1\\x00S\\x00VALUE\\x00')\n",
        encoding="utf-8",
    )
    launcher.chmod(0o700)
    config = tmp_path / "integration.rc"
    config.write_text(shell_function(shell, launcher, config) + "\n", encoding="utf-8")
    script = (
        f"source {shlex.quote(str(config))}; export VALUE=before; envedit; printf '%s' \"$VALUE\""
    )
    result = subprocess.run(
        ["bash", "--noprofile", "--norc", "-c", script]
        if shell == "bash"
        else ["zsh", "-f", "-c", script],
        capture_output=True,
        check=False,
        text=True,
    )
    assert result.stdout == "before"


def test_bash_rolls_back_earlier_assignments_when_a_readonly_update_fails(tmp_path):
    if not shutil.which("bash"):
        pytest.skip("bash is not installed")
    launcher = tmp_path / "rollback-transport"
    source_root = Path(__file__).parents[1] / "src"
    launcher.write_text(
        f"#!{sys.executable}\n"
        "import os, sys\n"
        f"sys.path.insert(0, {str(source_root)!r})\n"
        "from envedit_cli.model import EnvironmentChange\n"
        "from envedit_cli.protocol import write_result\n"
        "write_result(1, [\n"
        "    EnvironmentChange('VALUE', os.environ.get('VALUE'), 'after'),\n"
        "    EnvironmentChange('READONLY_TARGET', 'readonly', None),\n"
        "])\n",
        encoding="utf-8",
    )
    launcher.chmod(0o700)
    config = tmp_path / "integration.rc"
    config.write_text(shell_function("bash", launcher, config) + "\n", encoding="utf-8")
    script = (
        f"source {shlex.quote(str(config))}; export VALUE=before; "
        "readonly READONLY_TARGET=readonly; envedit; printf '%s' \"$VALUE\""
    )
    result = subprocess.run(
        ["bash", "--noprofile", "--norc", "-c", script],
        env={"HOME": str(tmp_path), "PATH": "/usr/bin:/bin"},
        capture_output=True,
        check=False,
        text=True,
    )

    assert result.stdout == "before"
    assert result.returncode == 0
    assert "rollback was attempted" in result.stderr
