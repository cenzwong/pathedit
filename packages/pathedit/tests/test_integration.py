"""Pseudo-terminal coverage for shell capture and the curses transport."""

import errno
import os
import pty
import select
import shlex
import shutil
import sys
import termios
import time
from pathlib import Path

import pytest

from pathedit.shell import shell_function


@pytest.mark.parametrize("shell", ["bash", "zsh"])
@pytest.mark.parametrize("action", ["add", "cancel"])
def test_shell_function_captures_only_updated_path(tmp_path, shell, action):
    executable = shutil.which(shell)
    if not executable:
        pytest.skip(f"{shell} is not installed")
    launcher = tmp_path / "pathedit-test-launcher"
    source_root = repr(str(Path(__file__).parents[1] / "src"))
    launcher.write_text(
        f"#!{sys.executable}\n"
        "import sys\n"
        f"sys.path.insert(0, {source_root})\n"
        "from pathedit.cli import main\n"
        "raise SystemExit(main())\n",
        encoding="utf-8",
    )
    launcher.chmod(0o700)
    config = tmp_path / "integration.rc"
    config.write_text(shell_function(shell, str(launcher)) + "\n", encoding="utf-8")
    script = (
        f"source {config}; PATH=/bin; export PATH; pathedit; printf '\\nRESULT:%s\\n' \"$PATH\""
    )

    pid, master = pty.fork()
    if pid == 0:
        env = os.environ.copy()
        env.update({"TERM": "xterm-256color", "PATH": "/usr/bin:/bin", "SHELL": f"/bin/{shell}"})
        flags = ["--noprofile", "--norc", "-i"] if shell == "bash" else ["-f", "-i"]
        os.execve(executable, [executable, *flags, "-c", script], env)

    output = bytearray()
    deadline = time.monotonic() + 12
    try:

        def receive_until(token: bytes) -> None:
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
                pytest.fail(f"did not see {token!r}; output was {output.decode(errors='replace')}")

        receive_until(b"PathEdit")
        if action == "add":
            os.write(master, b"a")
            receive_until(b"Add directory:")
            os.write(master, b"/tmp/with space;printf hacked\n")
            receive_until(b"Added.")
            os.write(master, b"s")
            receive_until(b"Apply this PATH to the current shell?")
            os.write(master, b"y\n")
            expected = "RESULT:/bin:/tmp/with space;printf hacked"
        elif action == "cancel":
            os.write(master, b"q")
            receive_until(b"Discard unsaved changes?")
            os.write(master, b"y\n")
            expected = "RESULT:/bin"
        receive_until(b"RESULT:")
        decoded = output.decode(errors="replace")
        assert "RESULT:" + decoded.split("RESULT:", 1)[1].splitlines()[0].strip() == expected
        terminal_flags = termios.tcgetattr(master)[3]
        assert terminal_flags & termios.ECHO
        assert terminal_flags & termios.ICANON
    finally:
        try:
            os.kill(pid, 9)
        except ProcessLookupError:
            pass
        os.close(master)


def test_ctrl_c_restores_terminal_and_preserves_parent_path(tmp_path):
    executable = shutil.which("bash")
    if not executable:
        pytest.skip("bash is not installed")
    launcher = tmp_path / "pathedit-test-launcher"
    source_root = repr(str(Path(__file__).parents[1] / "src"))
    launcher.write_text(
        f"#!{sys.executable}\n"
        "import sys\n"
        f"sys.path.insert(0, {source_root})\n"
        "from pathedit.cli import main\n"
        "raise SystemExit(main())\n",
        encoding="utf-8",
    )
    launcher.chmod(0o700)
    config = tmp_path / "integration.rc"
    config.write_text(shell_function("bash", str(launcher)) + "\n", encoding="utf-8")

    pid, master = pty.fork()
    if pid == 0:
        env = os.environ.copy()
        env.update({"TERM": "xterm-256color", "PATH": "/usr/bin:/bin", "PS1": "READY> "})
        os.execve(executable, [executable, "--noprofile", "--norc", "-i"], env)

    output = bytearray()
    deadline = time.monotonic() + 12

    def receive_until(token: bytes) -> None:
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
            pytest.fail(f"did not see {token!r}; output was {output.decode(errors='replace')}")

    try:
        receive_until(b"READY> ")
        output.clear()
        os.write(master, f"source {shlex.quote(str(config))}\n".encode())
        receive_until(b"READY> ")
        output.clear()
        os.write(master, b"PATH=/bin; export PATH\n")
        receive_until(b"READY> ")
        output.clear()
        before_flags = termios.tcgetattr(master)[3]
        os.write(master, b"pathedit\n")
        receive_until(b"PathEdit")
        os.write(master, b"\x03")
        receive_until(b"READY> ")
        output.clear()
        os.write(master, b"printf '\\nRESULT:%s\\n' \"$PATH\"\n")
        receive_until(b"RESULT:/bin")
        receive_until(b"READY> ")
        decoded = output.decode(errors="replace")
        assert "RESULT:/bin" in decoded
        terminal_flags = termios.tcgetattr(master)[3]
        mode_mask = termios.ECHO | termios.ICANON
        assert terminal_flags & mode_mask == before_flags & mode_mask
    finally:
        try:
            os.kill(pid, 9)
        except ProcessLookupError:
            pass
        os.close(master)
