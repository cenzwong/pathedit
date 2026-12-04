"""Safe, reversible Bash and Zsh integration for the current shell."""

from __future__ import annotations

import os
import shlex
import shutil
import stat
import subprocess
import sys
import tempfile
from pathlib import Path

INTEGRATION_START = "# >>> envedit shell integration >>>"
INTEGRATION_END = "# <<< envedit shell integration <<<"


def shell_function(shell: str, executable: str, rc_file: str | Path | None = None) -> str:
    """Return a marked shell function that stages and applies a NUL-safe result."""
    if shell not in {"bash", "zsh"}:
        raise ValueError("EnvEdit supports Bash and Zsh integration.")
    exe = shlex.quote(str(executable))
    rc = shlex.quote(str(Path(rc_file).expanduser())) if rc_file is not None else "''"
    apply_loop = _bash_apply_loop() if shell == "bash" else _zsh_apply_loop()
    # Keep the process-substitution TUI in the foreground terminal process group.
    shell_setup = "    emulate -L zsh\n    unsetopt monitor\n" if shell == "zsh" else ""
    return f"""{INTEGRATION_START}
envedit() {{
{shell_setup}    case "${{1-}}" in
        list|--help|--version|-h) ENVEDIT_RC_FILE={rc} {exe} "$@"; return $? ;;
        init|uninstall)
            ENVEDIT_SHELL_INTEGRATION={shell} ENVEDIT_RC_FILE={rc} {exe} "$@"
            return $? ;;
        edit) if [ "$#" -gt 1 ]; then {exe} "$@"; return $?; fi ;;
        "") ;;
        *) {exe} "$@"; return $? ;;
    esac

    local __ENVEDIT_INTERNAL_HEADER=0 __ENVEDIT_INTERNAL_DONE=0
    local __ENVEDIT_INTERNAL_BAD=0 __ENVEDIT_INTERNAL_STATUS=4
    local __ENVEDIT_INTERNAL_OP __ENVEDIT_INTERNAL_NAME
    local __ENVEDIT_INTERNAL_OLD_SET __ENVEDIT_INTERNAL_OLD
    local __ENVEDIT_INTERNAL_NEW __ENVEDIT_INTERNAL_FIELD
    local -a __ENVEDIT_INTERNAL_OPS=() __ENVEDIT_INTERNAL_NAMES=()
    local -a __ENVEDIT_INTERNAL_OLD_SETS=() __ENVEDIT_INTERNAL_OLD_VALUES=()
    local -a __ENVEDIT_INTERNAL_NEW_VALUES=()

    while IFS= read -r -d '' __ENVEDIT_INTERNAL_OP; do
        if [ "$__ENVEDIT_INTERNAL_DONE" -eq 1 ]; then
            __ENVEDIT_INTERNAL_BAD=1
            break
        fi
        if [ "$__ENVEDIT_INTERNAL_HEADER" -eq 0 ]; then
            if [ "$__ENVEDIT_INTERNAL_OP" != "ENVEDIT/1" ]; then
                __ENVEDIT_INTERNAL_BAD=1
                break
            fi
            __ENVEDIT_INTERNAL_HEADER=1
            continue
        fi
        if ! IFS= read -r -d '' __ENVEDIT_INTERNAL_NAME \\
            || ! IFS= read -r -d '' __ENVEDIT_INTERNAL_OLD_SET \\
            || ! IFS= read -r -d '' __ENVEDIT_INTERNAL_OLD \\
            || ! IFS= read -r -d '' __ENVEDIT_INTERNAL_NEW; then
            __ENVEDIT_INTERNAL_BAD=1
            break
        fi
        if [ "$__ENVEDIT_INTERNAL_OP" = "END" ]; then
            if [ -n "$__ENVEDIT_INTERNAL_OLD_SET" ] \\
                || [ -n "$__ENVEDIT_INTERNAL_OLD" ] \\
                || [ -n "$__ENVEDIT_INTERNAL_NEW" ]; then
                __ENVEDIT_INTERNAL_BAD=1
                break
            fi
            case "$__ENVEDIT_INTERNAL_NAME" in
                0|3)
                    __ENVEDIT_INTERNAL_STATUS=$__ENVEDIT_INTERNAL_NAME
                    if [ "$__ENVEDIT_INTERNAL_STATUS" = "3" ] \\
                        && [ "${{#__ENVEDIT_INTERNAL_OPS[@]}}" -ne 0 ]; then
                        __ENVEDIT_INTERNAL_BAD=1
                        break
                    fi
                    __ENVEDIT_INTERNAL_DONE=1
                    ;;
                *) __ENVEDIT_INTERNAL_BAD=1 ;;
            esac
            continue
        fi
        case "$__ENVEDIT_INTERNAL_NAME" in
            ""|[!a-zA-Z_]*|*[!a-zA-Z0-9_]*)
                __ENVEDIT_INTERNAL_BAD=1
                break
                ;;
        esac
        case "$__ENVEDIT_INTERNAL_NAME" in
            ENVEDIT_SHELL_INTEGRATION|ENVEDIT_RC_FILE|__ENVEDIT_INTERNAL_*)
                __ENVEDIT_INTERNAL_BAD=1
                break
                ;;
        esac
        for __ENVEDIT_INTERNAL_FIELD in "${{__ENVEDIT_INTERNAL_NAMES[@]}}"; do
            if [ "$__ENVEDIT_INTERNAL_FIELD" = "$__ENVEDIT_INTERNAL_NAME" ]; then
                __ENVEDIT_INTERNAL_BAD=1
                break
            fi
        done
        if [ "$__ENVEDIT_INTERNAL_BAD" -ne 0 ]; then
            break
        fi
        case "$__ENVEDIT_INTERNAL_OP:$__ENVEDIT_INTERNAL_OLD_SET" in
            S:0|S:1)
                if [ "$__ENVEDIT_INTERNAL_OLD_SET" = "0" ] \\
                    && [ -n "$__ENVEDIT_INTERNAL_OLD" ]; then
                    __ENVEDIT_INTERNAL_BAD=1
                    break
                fi
                __ENVEDIT_INTERNAL_OPS+=("$__ENVEDIT_INTERNAL_OP")
                __ENVEDIT_INTERNAL_NAMES+=("$__ENVEDIT_INTERNAL_NAME")
                __ENVEDIT_INTERNAL_OLD_SETS+=("$__ENVEDIT_INTERNAL_OLD_SET")
                __ENVEDIT_INTERNAL_OLD_VALUES+=("$__ENVEDIT_INTERNAL_OLD")
                __ENVEDIT_INTERNAL_NEW_VALUES+=("$__ENVEDIT_INTERNAL_NEW")
                ;;
            U:1)
                if [ -n "$__ENVEDIT_INTERNAL_NEW" ]; then
                    __ENVEDIT_INTERNAL_BAD=1
                    break
                fi
                __ENVEDIT_INTERNAL_OPS+=("$__ENVEDIT_INTERNAL_OP")
                __ENVEDIT_INTERNAL_NAMES+=("$__ENVEDIT_INTERNAL_NAME")
                __ENVEDIT_INTERNAL_OLD_SETS+=("$__ENVEDIT_INTERNAL_OLD_SET")
                __ENVEDIT_INTERNAL_OLD_VALUES+=("$__ENVEDIT_INTERNAL_OLD")
                __ENVEDIT_INTERNAL_NEW_VALUES+=("")
                ;;
            *)
                __ENVEDIT_INTERNAL_BAD=1
                break
                ;;
        esac
    done < <(ENVEDIT_SHELL_INTEGRATION={shell} ENVEDIT_RC_FILE={rc} {exe} --emit-env)

    if [ -n "$__ENVEDIT_INTERNAL_OP" ]; then
        __ENVEDIT_INTERNAL_BAD=1
    fi
    if [ "$__ENVEDIT_INTERNAL_BAD" -ne 0 ] \\
        || [ "$__ENVEDIT_INTERNAL_HEADER" -ne 1 ] \\
        || [ "$__ENVEDIT_INTERNAL_DONE" -ne 1 ]; then
        printf '%s\\n' 'EnvEdit received an incomplete or invalid shell update.' >&2
        return 4
    fi
    if [ "$__ENVEDIT_INTERNAL_STATUS" -ne 0 ]; then
        return "$__ENVEDIT_INTERNAL_STATUS"
    fi
    {apply_loop}
    return 0
}}
{INTEGRATION_END}"""


def _bash_apply_loop() -> str:
    return r"""    local __ENVEDIT_INTERNAL_I __ENVEDIT_INTERNAL_J
    local __ENVEDIT_INTERNAL_FAILED __ENVEDIT_INTERNAL_ASSIGN
    for ((
        __ENVEDIT_INTERNAL_I=0;
        __ENVEDIT_INTERNAL_I<${#__ENVEDIT_INTERNAL_OPS[@]};
        __ENVEDIT_INTERNAL_I++
    )); do
        __ENVEDIT_INTERNAL_FAILED=0
        __ENVEDIT_INTERNAL_ASSIGN=${__ENVEDIT_INTERNAL_NAMES[$__ENVEDIT_INTERNAL_I]}=${__ENVEDIT_INTERNAL_NEW_VALUES[$__ENVEDIT_INTERNAL_I]}
        if [ "${__ENVEDIT_INTERNAL_OPS[$__ENVEDIT_INTERNAL_I]}" = "S" ]; then
            if export "$__ENVEDIT_INTERNAL_ASSIGN" 2>/dev/null; then
                :
            else
                __ENVEDIT_INTERNAL_FAILED=1
            fi
        else
            if unset "${__ENVEDIT_INTERNAL_NAMES[$__ENVEDIT_INTERNAL_I]}" 2>/dev/null; then
                :
            else
                __ENVEDIT_INTERNAL_FAILED=1
            fi
        fi
        if [ "$__ENVEDIT_INTERNAL_FAILED" -ne 0 ]; then
            for ((
                __ENVEDIT_INTERNAL_J=__ENVEDIT_INTERNAL_I;
                __ENVEDIT_INTERNAL_J>=0;
                __ENVEDIT_INTERNAL_J--
            )); do
                if [ "${__ENVEDIT_INTERNAL_OLD_SETS[$__ENVEDIT_INTERNAL_J]}" = "1" ]; then
                    __ENVEDIT_INTERNAL_ASSIGN=${__ENVEDIT_INTERNAL_NAMES[$__ENVEDIT_INTERNAL_J]}=${__ENVEDIT_INTERNAL_OLD_VALUES[$__ENVEDIT_INTERNAL_J]}
                    export "$__ENVEDIT_INTERNAL_ASSIGN" 2>/dev/null || :
                else
                    unset "${__ENVEDIT_INTERNAL_NAMES[$__ENVEDIT_INTERNAL_J]}" 2>/dev/null || :
                fi
            done
            printf '%s\n' 'EnvEdit could not apply the update; rollback was attempted.' >&2
            return 1
        fi
    done"""


def _zsh_apply_loop() -> str:
    return r"""    local __ENVEDIT_INTERNAL_I __ENVEDIT_INTERNAL_J
    local __ENVEDIT_INTERNAL_FAILED __ENVEDIT_INTERNAL_ASSIGN
    for ((
        __ENVEDIT_INTERNAL_I=1;
        __ENVEDIT_INTERNAL_I<=${#__ENVEDIT_INTERNAL_OPS[@]};
        __ENVEDIT_INTERNAL_I++
    )); do
        __ENVEDIT_INTERNAL_FAILED=0
        __ENVEDIT_INTERNAL_ASSIGN=${__ENVEDIT_INTERNAL_NAMES[$__ENVEDIT_INTERNAL_I]}=${__ENVEDIT_INTERNAL_NEW_VALUES[$__ENVEDIT_INTERNAL_I]}
        if [ "${__ENVEDIT_INTERNAL_OPS[$__ENVEDIT_INTERNAL_I]}" = "S" ]; then
            if export "$__ENVEDIT_INTERNAL_ASSIGN" 2>/dev/null; then
                :
            else
                __ENVEDIT_INTERNAL_FAILED=1
            fi
        else
            if unset "${__ENVEDIT_INTERNAL_NAMES[$__ENVEDIT_INTERNAL_I]}" 2>/dev/null; then
                :
            else
                __ENVEDIT_INTERNAL_FAILED=1
            fi
        fi
        if [ "$__ENVEDIT_INTERNAL_FAILED" -ne 0 ]; then
            for ((
                __ENVEDIT_INTERNAL_J=__ENVEDIT_INTERNAL_I;
                __ENVEDIT_INTERNAL_J>=1;
                __ENVEDIT_INTERNAL_J--
            )); do
                if [ "${__ENVEDIT_INTERNAL_OLD_SETS[$__ENVEDIT_INTERNAL_J]}" = "1" ]; then
                    __ENVEDIT_INTERNAL_ASSIGN=${__ENVEDIT_INTERNAL_NAMES[$__ENVEDIT_INTERNAL_J]}=${__ENVEDIT_INTERNAL_OLD_VALUES[$__ENVEDIT_INTERNAL_J]}
                    export "$__ENVEDIT_INTERNAL_ASSIGN" 2>/dev/null || :
                else
                    unset "${__ENVEDIT_INTERNAL_NAMES[$__ENVEDIT_INTERNAL_J]}" 2>/dev/null || :
                fi
            done
            printf '%s\n' 'EnvEdit could not apply the update; rollback was attempted.' >&2
            return 1
        fi
    done"""


def update_managed_block(text: str, block: str | None) -> str:
    starts, ends = text.count(INTEGRATION_START), text.count(INTEGRATION_END)
    if starts != ends or starts > 1:
        raise ValueError("EnvEdit managed markers are malformed or duplicated.")
    if starts == 1:
        left = text.index(INTEGRATION_START)
        right = text.index(INTEGRATION_END, left) + len(INTEGRATION_END)
        if text.index(INTEGRATION_END) < left:
            raise ValueError("EnvEdit managed markers are out of order.")
        return text[:left] + (block or "") + text[right:]
    if block:
        separator = "" if not text or text.endswith("\n") else "\n"
        return text + separator + block
    return text


def safe_update_file(path: Path, transform, *, create: bool = False) -> bool:
    """Atomically update a regular config file and preserve its mode."""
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
    encoded = transform(text).encode("utf-8")
    if encoded == before:
        return False
    mode = stat.S_IMODE(original_stat.st_mode) if original_stat else 0o600
    fd, temp_name = tempfile.mkstemp(prefix=f".{path.name}.envedit-", dir=path.parent)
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
    raise ValueError("EnvEdit supports Bash and Zsh integration.")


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
    return name if result.returncode == 0 and name in {"bash", "zsh"} else ""


def find_executable() -> str | None:
    candidate = shutil.which("envedit")
    if candidate:
        return str(Path(candidate).resolve())
    fallback = Path(sys.argv[0]).expanduser()
    if fallback.is_file() and os.access(fallback, os.X_OK):
        return str(fallback.resolve())
    return None
