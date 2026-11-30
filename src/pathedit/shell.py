"""Safe, reversible edits to Bash and Zsh startup files."""

from __future__ import annotations

import os
import shlex
import shutil
import stat
import subprocess
import tempfile
from pathlib import Path

INTEGRATION_START = "# >>> pathedit shell integration >>>"
INTEGRATION_END = "# <<< pathedit shell integration <<<"
PERSISTENT_START = "# >>> pathedit persistent PATH >>>"
PERSISTENT_END = "# <<< pathedit persistent PATH <<<"


def shell_function(shell: str, executable: str, rc_file: str | Path | None = None) -> str:
    if shell not in {"bash", "zsh"}:
        raise ValueError("PathEdit supports Bash and Zsh integration.")
    # Preserve the caller's path spelling; resolving can rewrite valid paths
    # such as /tmp/... to /private/tmp/... on macOS.
    exe = shlex.quote(str(executable))
    rc_value = shlex.quote(str(Path(rc_file).expanduser())) if rc_file is not None else "''"
    return f"""{INTEGRATION_START}
_pathedit_executable={exe}
_pathedit_rc_file={rc_value}
pathedit() {{
    case "${{1-}}" in
        list|check) PATHEDIT_RC_FILE="$_pathedit_rc_file" "$_pathedit_executable" "$@"; return $? ;;
        init|uninstall) \
            PATHEDIT_SHELL_INTEGRATION={shell} PATHEDIT_RC_FILE="$_pathedit_rc_file" \
            "$_pathedit_executable" "$@"; return $? ;;
        --help|--version|-h) "$_pathedit_executable" "$@"; return $? ;;
    esac
    case " $* " in
        *" --help "*|*" -h "*|*" --version "*) "$_pathedit_executable" "$@"; return $? ;;
    esac
    local _pathedit_result _pathedit_status
    _pathedit_result=$(PATHEDIT_SHELL_INTEGRATION={shell} \
        PATHEDIT_RC_FILE="$_pathedit_rc_file" "$_pathedit_executable" --emit-path "$@")
    _pathedit_status=$?
    if [ "$_pathedit_status" -eq 0 ]; then
        PATH=$_pathedit_result
        export PATH
    fi
    return "$_pathedit_status"
}}
{INTEGRATION_END}"""


def persistent_block(path_value: str) -> str:
    return f"{PERSISTENT_START}\nexport PATH={shlex.quote(path_value)}\n{PERSISTENT_END}"


def update_managed_block(text: str, start: str, end: str, block: str | None) -> str:
    starts, ends = text.count(start), text.count(end)
    if starts != ends or starts > 1:
        raise ValueError("Managed PathEdit markers are malformed or duplicated.")
    if starts == 1:
        left = text.index(start)
        right = text.index(end, left) + len(end)
        if text.index(end) < left:
            raise ValueError("Managed PathEdit markers are out of order.")
        result = text[:left] + (block or "") + text[right:]
    elif block:
        separator = "" if not text or text.endswith("\n") else "\n"
        result = text + separator + block
    else:
        result = text
    return result


def safe_update_file(path: Path, transform, *, create: bool = False) -> bool:
    """Atomically update a regular config file; return whether contents changed."""
    path = path.expanduser()
    if path.is_symlink():
        raise ValueError(f"Refusing to edit symbolic-link configuration: {path}")
    existed = path.exists()
    if not existed and not create:
        raise FileNotFoundError(path)
    before = path.read_bytes() if existed else b""
    original_stat = path.stat() if existed else None
    if original_stat and not original_stat.st_mode & (stat.S_IWUSR | stat.S_IWGRP | stat.S_IWOTH):
        raise PermissionError(f"Configuration is read-only: {path}")
    text = before.decode("utf-8")
    updated = transform(text)
    encoded = updated.encode("utf-8")
    if encoded == before:
        return False
    mode = stat.S_IMODE(original_stat.st_mode) if original_stat else 0o600
    fd, temp_name = tempfile.mkstemp(prefix=f".{path.name}.pathedit-", dir=path.parent)
    try:
        with os.fdopen(fd, "wb") as target:
            target.write(encoded)
            target.flush()
            os.fsync(target.fileno())
        os.chmod(temp_name, mode)
        if existed:
            current = path.stat()
            if path.read_bytes() != before or (current.st_dev, current.st_ino) != (
                original_stat.st_dev,
                original_stat.st_ino,
            ):
                raise RuntimeError(f"Configuration changed during update: {path}")
        elif path.exists():
            raise RuntimeError(f"Configuration appeared during update: {path}")
        os.replace(temp_name, path)
        return True
    finally:
        if os.path.exists(temp_name):
            os.unlink(temp_name)


def default_rc_file(shell: str, environ: dict[str, str] | None = None) -> Path:
    env = os.environ if environ is None else environ
    home = Path(env.get("HOME") or str(Path.home()))
    if shell == "zsh":
        return Path(env.get("ZDOTDIR") or str(home)).expanduser() / ".zshrc"
    if shell == "bash":
        return home / ".bashrc"
    raise ValueError("PathEdit supports Bash and Zsh integration.")


def detect_shell() -> str:
    try:
        result = subprocess.run(
            ["ps", "-p", str(os.getppid()), "-o", "comm="],
            check=False,
            capture_output=True,
            text=True,
            timeout=1,
        )
    except (OSError, subprocess.SubprocessError):
        return ""
    name = Path(result.stdout.strip()).name.lstrip("-")
    if result.returncode == 0 and name in {"bash", "zsh"}:
        return name
    return ""


def find_executable() -> str:
    candidate = shutil.which("pathedit")
    return str(Path(candidate).resolve()) if candidate else str(Path(os.sys.argv[0]).resolve())
