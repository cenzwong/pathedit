"""Command-line interface for safe current-shell environment editing."""

from __future__ import annotations

import argparse
import curses
import json
import os
import sys
from pathlib import Path

from envedit_cli import __version__
from envedit_cli.model import EnvironmentChange, EnvironmentModel, display_value, is_secret_name
from envedit_cli.protocol import write_result
from envedit_cli.shell import (
    INTEGRATION_END,
    INTEGRATION_START,
    default_rc_file,
    detect_shell,
    find_executable,
    safe_update_file,
    shell_function,
    update_managed_block,
)
from envedit_cli.tui import Cancelled, edit

EXIT_FAILURE = 1
EXIT_ARGUMENTS = 2
EXIT_CANCELLED = 3
EXIT_TERMINAL = 4
EXIT_CONFIG = 5


def parser() -> argparse.ArgumentParser:
    result = argparse.ArgumentParser(
        prog="envedit", description="Your environment, under your control."
    )
    result.add_argument("--version", action="version", version=f"envedit {__version__}")
    result.add_argument("--emit-env", action="store_true", help=argparse.SUPPRESS)
    commands = result.add_subparsers(dest="command")
    commands.add_parser("edit", help="edit exported variables in the current shell")
    listing = commands.add_parser("list", help="list exported variables from this process")
    listing.add_argument("--json", action="store_true", help="write the list as JSON")
    listing.add_argument(
        "--show-secrets",
        action="store_true",
        help="show values masked by the default secret-name heuristic",
    )
    init = commands.add_parser("init", help="install shell integration")
    init.add_argument("--shell", choices=("bash", "zsh"))
    init.add_argument("--rc-file", type=Path)
    uninstall = commands.add_parser("uninstall", help="remove shell integration")
    uninstall.add_argument("--shell", choices=("bash", "zsh"))
    uninstall.add_argument("--rc-file", type=Path)
    return result


def list_environment(model: EnvironmentModel, *, as_json: bool, show_secrets: bool) -> int:
    rows = []
    for name in model.names:
        value = model.get(name)
        assert value is not None
        redacted = is_secret_name(name) and not show_secrets
        shown = "<redacted>" if redacted else value
        rows.append({"name": name, "value": shown, "redacted": redacted})
    if as_json:
        print(json.dumps(rows))
    else:
        for row in rows:
            print(f"{row['name']}={display_value(row['name'], row['value'], reveal=show_secrets)}")
    return 0


def _confirm(prompt: str) -> bool:
    try:
        print(f"{prompt} [y/N] ", end="", file=sys.stderr, flush=True)
        with open("/dev/tty", encoding="utf-8") as tty:
            return tty.readline().strip().lower() == "y"
    except (EOFError, OSError, KeyboardInterrupt):
        return False


def _configuration_path(args: argparse.Namespace, shell: str) -> Path:
    if args.rc_file is not None:
        return args.rc_file.expanduser()
    integration_shell = os.environ.get("ENVEDIT_SHELL_INTEGRATION")
    integration_path = os.environ.get("ENVEDIT_RC_FILE")
    if integration_shell == shell and integration_path:
        return Path(integration_path).expanduser()
    return default_rc_file(shell)


def _integrated_shell() -> str:
    shell = os.environ.get("ENVEDIT_SHELL_INTEGRATION", "")
    return shell if shell in {"bash", "zsh"} else ""


def _init(args: argparse.Namespace) -> int:
    shell = args.shell or _integrated_shell() or detect_shell()
    if shell not in {"bash", "zsh"}:
        print("Could not detect Bash or Zsh. Specify --shell bash|zsh.", file=sys.stderr)
        return EXIT_CONFIG
    executable = find_executable()
    if executable is None:
        print("Could not locate the envedit executable on PATH.", file=sys.stderr)
        return EXIT_CONFIG
    path = _configuration_path(args, shell)
    block = shell_function(shell, executable, path)
    try:
        before = path.read_text(encoding="utf-8") if path.exists() else ""
        proposed = update_managed_block(before, block)
        if proposed == before:
            print(f"EnvEdit integration is already installed in {path}.")
            return 0
    except (OSError, UnicodeError, ValueError) as exc:
        print(f"Could not inspect {path}: {exc}", file=sys.stderr)
        return EXIT_CONFIG
    print(f"Proposed EnvEdit integration for {path}:\n\n{block}")
    if not _confirm("Install or update this shell integration?"):
        print("Cancelled.")
        return EXIT_CANCELLED
    try:
        safe_update_file(path, lambda text: update_managed_block(text, block), create=True)
    except (OSError, UnicodeError, ValueError, RuntimeError) as exc:
        print(f"Could not update {path}: {exc}", file=sys.stderr)
        return EXIT_CONFIG
    print("EnvEdit integration installed. Start a new shell or source the file to activate it.")
    return 0


def _uninstall(args: argparse.Namespace) -> int:
    shell = args.shell or _integrated_shell() or detect_shell()
    if shell not in {"bash", "zsh"}:
        print("Could not detect Bash or Zsh. Specify --shell bash|zsh.", file=sys.stderr)
        return EXIT_CONFIG
    path = _configuration_path(args, shell)
    try:
        before = path.read_text(encoding="utf-8")
        proposed = update_managed_block(before, None)
    except FileNotFoundError:
        print(f"No EnvEdit integration file found at {path}.")
        return 0
    except (OSError, UnicodeError, ValueError) as exc:
        print(f"Could not inspect {path}: {exc}", file=sys.stderr)
        return EXIT_CONFIG
    if proposed == before:
        print(f"No EnvEdit integration block found in {path}.")
        return 0
    start = before.index(INTEGRATION_START)
    end = before.index(INTEGRATION_END, start) + len(INTEGRATION_END)
    print(f"Proposed removal from {path}:\n\n{before[start:end]}")
    if not _confirm("Remove the EnvEdit shell integration?"):
        print("Cancelled.")
        return EXIT_CANCELLED
    try:
        safe_update_file(path, lambda text: update_managed_block(text, None))
    except (OSError, UnicodeError, ValueError, RuntimeError) as exc:
        print(f"Could not update {path}: {exc}", file=sys.stderr)
        return EXIT_CONFIG
    print("EnvEdit integration removed. The function in this shell remains until you restart it.")
    return 0


def _preview(changes: list[EnvironmentChange]) -> None:
    print("Environment change preview (values hidden):", file=sys.stderr)
    for change in changes:
        if change.old_value is None:
            old = "unset"
        elif change.old_value == "":
            old = "set to empty"
        else:
            old = "set"
        if change.new_value is None:
            new = "unset"
        elif change.new_value == "":
            new = "set to empty"
        else:
            new = "set"
        print(f"  {change.name}: {old} → {new}", file=sys.stderr)


def _interactive() -> int:
    if not _integrated_shell():
        print(
            "Current-shell editing needs the EnvEdit shell function. "
            "Run 'envedit init --shell bash|zsh'.",
            file=sys.stderr,
        )
        return EXIT_CONFIG
    try:
        tty_fd = os.open("/dev/tty", os.O_RDWR)
    except OSError:
        print("EnvEdit needs a controlling terminal.", file=sys.stderr)
        return EXIT_TERMINAL
    saved_in = os.dup(0)
    saved_out = os.dup(1)
    edited: EnvironmentModel | None = None
    status = 0
    try:
        os.dup2(tty_fd, 0)
        os.dup2(tty_fd, 1)
        edited = edit(EnvironmentModel.from_environment())
    except Cancelled:
        status = EXIT_CANCELLED
    except KeyboardInterrupt:
        status = EXIT_CANCELLED
    except curses.error as exc:
        print(f"Terminal error: {exc}", file=sys.stderr)
        status = EXIT_TERMINAL
    finally:
        os.dup2(saved_in, 0)
        os.close(saved_in)
        os.dup2(saved_out, 1)
        os.close(saved_out)
        os.close(tty_fd)
    if status == 0 and edited is not None:
        changes = edited.changes()
        if changes:
            _preview(changes)
            if not _confirm("Apply these changes to the current shell?"):
                status = EXIT_CANCELLED
        if status == 0:
            write_result(1, changes, 0)
            return 0
    if status == EXIT_CANCELLED:
        write_result(1, [], EXIT_CANCELLED)
        return EXIT_CANCELLED
    return status


def main(argv: list[str] | None = None) -> int:
    args = parser().parse_args(argv)
    if args.emit_env:
        if args.command is not None:
            print("--emit-env cannot be combined with a command.", file=sys.stderr)
            return EXIT_ARGUMENTS
        return _interactive()
    if args.command == "list":
        return list_environment(
            EnvironmentModel.from_environment(),
            as_json=args.json,
            show_secrets=args.show_secrets,
        )
    if args.command == "init":
        return _init(args)
    if args.command == "uninstall":
        return _uninstall(args)
    if args.command == "edit":
        print(
            "Run 'envedit edit' through the installed shell function to update the current shell. "
            "Install it with 'envedit init --shell bash|zsh'.",
            file=sys.stderr,
        )
        return EXIT_CONFIG
    parser().print_help()
    return EXIT_ARGUMENTS


if __name__ == "__main__":
    raise SystemExit(main())
