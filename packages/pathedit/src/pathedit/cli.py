"""Command-line interface and parent-shell PATH transport."""

from __future__ import annotations

import argparse
import curses
import difflib
import json
import os
import shlex
import shutil
import sys
from pathlib import Path

from pathedit import __version__
from pathedit.model import PathModel, entry_status, is_dynamic_entry, validate_serialized_path
from pathedit.shell import (
    INTEGRATION_END,
    INTEGRATION_START,
    PERSISTENT_END,
    PERSISTENT_START,
    default_rc_file,
    detect_shell,
    find_executable,
    persistent_block,
    safe_update_file,
    shell_function,
    update_managed_block,
)
from pathedit.tui import Cancelled, edit

EXIT_FAILURE = 1
EXIT_ARGUMENTS = 2
EXIT_CANCELLED = 3
EXIT_TERMINAL = 4
EXIT_CONFIG = 5


def parser() -> argparse.ArgumentParser:
    result = argparse.ArgumentParser(prog="pathedit", description="Your PATH, under your control.")
    result.add_argument("--version", action="version", version=f"pathedit {__version__}")
    result.add_argument("--emit-path", action="store_true", help=argparse.SUPPRESS)
    result.add_argument(
        "--persist", action="store_true", help="also save the edited PATH persistently"
    )
    commands = result.add_subparsers(dest="command")
    commands.add_parser("edit", help="edit PATH interactively")
    list_cmd = commands.add_parser("list", help="list PATH entries")
    list_cmd.add_argument("--json", action="store_true")
    add_cmd = commands.add_parser("add", help="append a directory")
    add_cmd.add_argument("directory")
    add_cmd.add_argument("--prepend", action="store_true")
    remove_cmd = commands.add_parser("remove", help="remove matching entries")
    remove_cmd.add_argument("directory")
    commands.add_parser("dedupe", help="remove exact duplicate entries")
    check_cmd = commands.add_parser("check", help="report PATH entry status")
    check_cmd.add_argument("--json", action="store_true")
    commands.add_parser("clean", help="preview and remove missing directories")
    init_cmd = commands.add_parser("init", help="install shell integration")
    init_cmd.add_argument("--shell", choices=("bash", "zsh"))
    init_cmd.add_argument("--rc-file", type=Path)
    uninit = commands.add_parser("uninstall", help="remove shell integration")
    uninit.add_argument("--shell", choices=("bash", "zsh"))
    uninit.add_argument("--rc-file", type=Path)
    return result


def _read_model() -> PathModel:
    return PathModel.from_environment()


def _status_rows(model: PathModel) -> list[dict[str, object]]:
    seen: set[str] = set()
    rows = []
    for index, entry in enumerate(model.entries):
        status = entry_status(entry.value, seen)
        rows.append({"index": index + 1, "path": entry.value, "status": status})
    return rows


def _list(model: PathModel, as_json: bool) -> int:
    rows = _status_rows(model)
    if as_json:
        print(json.dumps(rows, ensure_ascii=False))
    else:
        for row in rows:
            print(f"{row['index']:02d}  {row['path'] or '<empty>'}  {row['status']}")
    return 0


def _check(model: PathModel, as_json: bool) -> int:
    rows = _status_rows(model)
    if as_json:
        print(json.dumps(rows, ensure_ascii=False))
    else:
        for row in rows:
            print(f"{row['status']}: {row['path'] or '<empty>'}")
    return (
        1
        if any(row["status"] in {"MISSING", "INVALID", "RELATIVE", "EMPTY"} for row in rows)
        else 0
    )


def _confirm(prompt: str) -> bool:
    try:
        print(f"{prompt} [y/N] ", end="", file=sys.stderr, flush=True)
        with open("/dev/tty", encoding="utf-8") as tty:
            return tty.readline().strip().lower() == "y"
    except (EOFError, KeyboardInterrupt):
        return False


def _configuration_path(args, shell: str) -> Path:
    if args.rc_file:
        return args.rc_file.expanduser()
    integration_path = os.environ.get("PATHEDIT_RC_FILE")
    integrated_shell = os.environ.get("PATHEDIT_SHELL_INTEGRATION")
    if integration_path and integrated_shell == shell:
        return Path(integration_path).expanduser()
    return default_rc_file(shell)


def _init(args) -> int:
    shell = args.shell or os.environ.get("PATHEDIT_SHELL_INTEGRATION") or detect_shell()
    if shell not in {"bash", "zsh"}:
        print("Could not detect Bash or Zsh. Specify --shell bash|zsh.", file=sys.stderr)
        return EXIT_CONFIG
    path = _configuration_path(args, shell)
    block = shell_function(shell, find_executable(), path)
    print(f"Proposed shell integration for {shell} in {path}:\n\n{block}\n")
    if not path.exists() and not _confirm(f"Create {path} and install integration?"):
        print("Cancelled.")
        return EXIT_CANCELLED
    if path.exists() and not _confirm("Install this managed block?"):
        print("Cancelled.")
        return EXIT_CANCELLED
    try:
        changed = safe_update_file(
            path,
            lambda text: update_managed_block(text, INTEGRATION_START, INTEGRATION_END, block),
            create=True,
        )
    except (OSError, UnicodeError, ValueError, RuntimeError) as exc:
        print(f"Could not update {path}: {exc}", file=sys.stderr)
        return EXIT_CONFIG
    print("Shell integration installed." if changed else "Shell integration is already installed.")
    print(f"Open a new terminal or run: source {shlex.quote(str(path))}")
    return 0


def _uninstall(args) -> int:
    shell = args.shell or os.environ.get("PATHEDIT_SHELL_INTEGRATION") or detect_shell()
    if shell not in {"bash", "zsh"}:
        print("Could not detect Bash or Zsh. Specify --shell bash|zsh.", file=sys.stderr)
        return EXIT_CONFIG
    path = _configuration_path(args, shell)
    if not path.exists():
        print(f"Configuration does not exist: {path}", file=sys.stderr)
        return EXIT_CONFIG
    try:
        text = path.read_text(encoding="utf-8")
        proposed = update_managed_block(text, INTEGRATION_START, INTEGRATION_END, None)
    except (OSError, UnicodeError, ValueError) as exc:
        print(f"Could not inspect {path}: {exc}", file=sys.stderr)
        return EXIT_CONFIG
    if proposed == text:
        print("No PathEdit integration block found.")
        return 0
    start = text.index(INTEGRATION_START)
    end = text.index(INTEGRATION_END, start) + len(INTEGRATION_END)
    print(f"Proposed removal from {path}:\n\n{text[start:end]}")
    if not _confirm("Remove shell integration? Persistent PATH settings, if any, are separate."):
        print("Cancelled.")
        return EXIT_CANCELLED
    try:
        safe_update_file(
            path,
            lambda current: update_managed_block(current, INTEGRATION_START, INTEGRATION_END, None),
        )
    except (OSError, UnicodeError, ValueError, RuntimeError) as exc:
        print(f"Could not update {path}: {exc}", file=sys.stderr)
        return EXIT_CONFIG
    print("Integration removed. The function in this shell remains until you start a new session.")
    if PERSISTENT_START in proposed and _confirm(
        "Also remove the separately managed persistent PATH block?"
    ):
        try:
            safe_update_file(
                path,
                lambda current: update_managed_block(
                    current, PERSISTENT_START, PERSISTENT_END, None
                ),
            )
        except (OSError, UnicodeError, ValueError, RuntimeError) as exc:
            print(f"Could not remove persistent PATH block: {exc}", file=sys.stderr)
            return EXIT_CONFIG
    return 0


def _persist(path_value: str) -> bool | None:
    shell = os.environ.get("PATHEDIT_SHELL_INTEGRATION") or detect_shell()
    if shell not in {"bash", "zsh"}:
        print("Cannot determine integrated shell for persistent save.", file=sys.stderr)
        return None
    integration_path = os.environ.get("PATHEDIT_RC_FILE")
    integrated_shell = os.environ.get("PATHEDIT_SHELL_INTEGRATION")
    path = (
        Path(integration_path).expanduser()
        if integration_path and integrated_shell == shell
        else default_rc_file(shell)
    )
    block = persistent_block(path_value)
    print(f"Persistent PATH preview for {path}:\n\n{block}", file=sys.stderr)
    print("This snapshot may include temporary paths from runtime managers.", file=sys.stderr)
    dynamic = _dynamic_entries(path_value)
    if dynamic:
        print("Likely dynamic environment paths:", file=sys.stderr)
        for entry in dynamic:
            print(f"  {entry}", file=sys.stderr)
        if not _confirm("Persist these likely temporary entries anyway?"):
            return False
    if not _confirm("Save this PATH for future shell sessions?"):
        return False
    try:
        safe_update_file(
            path, lambda text: update_managed_block(text, PERSISTENT_START, PERSISTENT_END, block)
        )
    except (OSError, UnicodeError, ValueError, RuntimeError) as exc:
        print(f"Could not persist PATH: {exc}", file=sys.stderr)
        return None
    return True


def _interactive(model: PathModel, persist: bool, emit: bool) -> int:
    try:
        tty_fd = os.open("/dev/tty", os.O_RDWR)
    except OSError:
        print("PathEdit needs a controlling terminal.", file=sys.stderr)
        return EXIT_TERMINAL
    saved_in = os.dup(0)
    saved_out = os.dup(1)
    try:
        os.dup2(tty_fd, 0)
        os.dup2(tty_fd, 1)
        edited, persist_requested = edit(model, persist=persist)
    except Cancelled:
        print("Cancelled; PATH was not changed.", file=sys.stderr)
        return EXIT_CANCELLED
    except KeyboardInterrupt:
        print("Interrupted; PATH was not changed.", file=sys.stderr)
        return EXIT_CANCELLED
    except curses.error as exc:
        print(f"Terminal error: {exc}", file=sys.stderr)
        return EXIT_TERMINAL
    finally:
        os.dup2(saved_in, 0)
        os.close(saved_in)
        os.dup2(saved_out, 1)
        os.close(saved_out)
        os.close(tty_fd)
    try:
        value = edited.serialize()
        validate_serialized_path(value)
    except ValueError as exc:
        print(str(exc), file=sys.stderr)
        return EXIT_FAILURE
    original_value = model.serialize()
    if value != original_value:
        _show_path_preview(original_value, value)
        if not _confirm("Apply this PATH to the current shell?"):
            return EXIT_CANCELLED
    entries = value.split(os.pathsep) if value else []
    if any(entry in {"", "."} for entry in entries) and not _confirm(
        "PATH includes an empty entry or current directory, which may run local commands first. "
        "Apply anyway?"
    ):
        return EXIT_CANCELLED
    relative = [entry for entry in entries if entry and not Path(entry).is_absolute()]
    if relative and not _confirm(
        "PATH includes relative entries: " + ", ".join(relative) + ". Apply anyway?"
    ):
        return EXIT_CANCELLED
    if _has_dangerous_path(value) and not _confirm(
        "PATH is empty or removes both /usr/bin and /bin. Apply anyway?"
    ):
        return EXIT_CANCELLED
    installed_dirs = _installed_directories()
    original_dirs = _path_directories(model.serialize())
    proposed_dirs = _path_directories(value)
    removed_dirs = installed_dirs & original_dirs - proposed_dirs
    if removed_dirs:
        removed_dir = sorted(removed_dirs)[0]
        if not _confirm(
            f"This removes PathEdit's install directory ({removed_dir}) from PATH. Apply anyway?"
        ):
            return EXIT_CANCELLED
    if persist_requested:
        persisted = _persist(value)
        if persisted is None:
            return EXIT_CONFIG
        if not persisted:
            return EXIT_CANCELLED
    if emit:
        os.write(1, (value + "\n").encode("utf-8"))
    else:
        print("PATH saved in this process. Use shell integration to update the parent shell.")
    return 0


def _has_dangerous_path(value: str) -> bool:
    if not value:
        return True
    values = set(value.split(os.pathsep))
    return not ({"/usr/bin", "/bin"} & values)


def _path_directories(value: str) -> set[str]:
    return {
        identity
        for entry in value.split(os.pathsep)
        if entry
        for identity in _path_identities(entry)
    }


def _path_identities(value: str) -> set[str]:
    path = Path(value).absolute()
    identities = {str(path)}
    try:
        identities.add(str(path.resolve()))
    except (OSError, RuntimeError):
        pass
    return identities


def _installed_directories() -> set[str]:
    candidates = [sys.argv[0]]
    located = shutil.which("pathedit")
    if located:
        candidates.append(located)
    return {
        identity
        for candidate in candidates
        for identity in _path_identities(str(Path(candidate).parent))
    }


def _show_path_preview(original: str, updated: str) -> None:
    before = original.split(os.pathsep) if original else []
    after = updated.split(os.pathsep) if updated else []
    lines = list(
        difflib.unified_diff(
            before, after, fromfile="current PATH", tofile="proposed PATH", lineterm=""
        )
    )
    print("PATH change preview:", file=sys.stderr)
    for line in lines:
        print(line, file=sys.stderr)


def _dynamic_entries(path_value: str) -> list[str]:
    return [entry for entry in path_value.split(os.pathsep) if is_dynamic_entry(entry)]


def _onboard() -> int:
    shell = detect_shell()
    rc = default_rc_file(shell) if shell else None
    print(
        "Welcome to PathEdit\n\nShell integration is required to update your current shell's PATH."
    )
    print(f"Detected shell: {shell or 'unknown'}\nConfiguration: {rc or 'specify Bash or Zsh'}")
    if shell and _confirm("Enable shell integration?"):

        class Args:
            pass

        args = Args()
        args.shell = shell
        args.rc_file = None
        return _init(args)
    print("Install later with: pathedit init --shell bash|zsh")
    return 0


def main(argv: list[str] | None = None) -> int:
    args = parser().parse_args(argv)
    model = _read_model()
    if args.command == "list":
        return _list(model, args.json)
    if args.command == "check":
        return _check(model, args.json)
    if args.command == "init":
        return _init(args)
    if args.command == "uninstall":
        return _uninstall(args)
    if args.command in {"add", "remove", "dedupe", "clean"}:
        if not args.emit_path and not os.environ.get("PATHEDIT_SHELL_INTEGRATION"):
            print(
                "This command cannot update the parent shell. "
                "Install shell integration with 'pathedit init'.",
                file=sys.stderr,
            )
            return EXIT_FAILURE
        if args.command == "add":
            try:
                model.add(args.directory, 0 if args.prepend else None)
            except ValueError as exc:
                print(str(exc), file=sys.stderr)
                return EXIT_ARGUMENTS
        elif args.command == "remove":
            model.remove_value(args.directory)
        elif args.command == "dedupe":
            model.deduplicate()
        elif args.command == "clean":
            indices = set(model.missing_indices())
            for i in sorted(indices):
                print(f"Remove missing entry: {model.entries[i].value}", file=sys.stderr)
            if indices and not _confirm("Remove these entries?"):
                return EXIT_CANCELLED
            model.entries = [entry for i, entry in enumerate(model.entries) if i not in indices]
        try:
            value = model.serialize()
            validate_serialized_path(value)
        except ValueError as exc:
            print(str(exc), file=sys.stderr)
            return EXIT_ARGUMENTS
        if args.emit_path:
            os.write(1, (value + "\n").encode("utf-8"))
        else:
            print("Updated PATH in this process only.")
        return 0
    if args.command in (None, "edit"):
        if not args.emit_path and not os.environ.get("PATHEDIT_SHELL_INTEGRATION"):
            return _onboard()
        return _interactive(model, args.persist, args.emit_path)
    return EXIT_ARGUMENTS


if __name__ == "__main__":
    raise SystemExit(main())
