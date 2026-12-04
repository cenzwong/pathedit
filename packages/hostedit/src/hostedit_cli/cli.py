"""Command-line interface for HostEdit."""

from __future__ import annotations

import argparse
import curses
import difflib
import json
import sys
from pathlib import Path

from hostedit_cli import __version__
from hostedit_cli.model import HostsDocument
from hostedit_cli.store import (
    ConcurrentUpdateError,
    HostsSnapshot,
    read_hosts_snapshot,
    safe_write_hosts_file,
)
from hostedit_cli.tui import Cancelled, edit

DEFAULT_HOSTS_FILE = Path("/etc/hosts")
EXIT_FAILURE = 1
EXIT_CANCELLED = 3
EXIT_TERMINAL = 4


def parser() -> argparse.ArgumentParser:
    result = argparse.ArgumentParser(
        prog="hostedit",
        description="Inspect and safely edit native hosts-file entries.",
    )
    result.add_argument("--version", action="version", version=f"hostedit {__version__}")
    result.add_argument(
        "--file",
        type=Path,
        default=DEFAULT_HOSTS_FILE,
        help="hosts file to use (default: /etc/hosts)",
    )
    commands = result.add_subparsers(dest="command")
    list_cmd = commands.add_parser("list", help="list parsed entries without writing")
    list_cmd.add_argument(
        "--search", metavar="TEXT", help="filter entries by address, name, or comment"
    )
    list_cmd.add_argument("--json", action="store_true", help="write entries as JSON")
    commands.add_parser("edit", help="stage, preview, and optionally save changes")
    return result


def _list(document: HostsDocument, search: str | None, as_json: bool) -> int:
    indices = set(document.search(search or ""))
    duplicates = document.duplicate_names()
    rows = []
    for line_index, entry in document.entry_rows():
        if line_index not in indices:
            continue
        duplicate_names = document.duplicate_names_for_line(line_index)
        rows.append(
            {
                "line": line_index + 1,
                "address": entry.address,
                "canonical_name": entry.canonical_name,
                "aliases": list(entry.aliases),
                "comment": entry.comment.strip(),
                "duplicate_names": list(dict.fromkeys(duplicate_names)),
            }
        )
    if as_json:
        print(json.dumps(rows, ensure_ascii=True))
        return 0
    for row in rows:
        names = " ".join([row["canonical_name"], *row["aliases"]])
        line = f"{row['line']:04d}  {row['address']}  {names}"
        if row["comment"]:
            line += f" {row['comment']}"
        duplicate_names = row["duplicate_names"]
        if duplicate_names:
            line += "  [DUPLICATE: " + ", ".join(duplicate_names) + "]"
        print(line)
    if duplicates and not rows:
        print(f"{len(duplicates)} duplicate host name(s) exist outside this search result.")
    return 0


def _confirm(message: str) -> bool:
    try:
        print(f"{message} [y/N] ", end="", file=sys.stderr, flush=True)
        with open("/dev/tty", encoding="utf-8") as tty:
            return tty.readline().strip().casefold() == "y"
    except (EOFError, KeyboardInterrupt, OSError):
        return False


def _show_preview(path: Path, before: bytes, after: bytes) -> None:
    old_text = before.decode("utf-8", errors="surrogateescape")
    new_text = after.decode("utf-8", errors="surrogateescape")
    old_lines = old_text.splitlines(keepends=True)
    new_lines = new_text.splitlines(keepends=True)
    diff = list(
        difflib.unified_diff(
            old_lines,
            new_lines,
            fromfile=str(path),
            tofile=f"{path} (proposed)",
            n=max(len(old_lines), len(new_lines), 1),
        )
    )
    sys.stderr.writelines(diff)
    if diff and not diff[-1].endswith(("\n", "\r")):
        print(file=sys.stderr)


def _load(path: Path) -> tuple[HostsSnapshot, HostsDocument]:
    snapshot = read_hosts_snapshot(path)
    return snapshot, HostsDocument.from_bytes(snapshot.content)


def _edit(path: Path) -> int:
    try:
        snapshot, document = _load(path)
    except (OSError, ValueError) as exc:
        print(f"Could not read hosts file {path}: {exc}", file=sys.stderr)
        return EXIT_FAILURE

    try:
        proposed_document = edit(document)
    except Cancelled:
        print("Cancelled; hosts file was not changed.", file=sys.stderr)
        return EXIT_CANCELLED
    except KeyboardInterrupt:
        print("Interrupted; hosts file was not changed.", file=sys.stderr)
        return EXIT_CANCELLED
    except curses.error as exc:
        print(f"Terminal error: {exc}", file=sys.stderr)
        return EXIT_TERMINAL

    proposed = proposed_document.to_bytes()
    if proposed == snapshot.content:
        print("No staged changes.")
        return 0
    _show_preview(path, snapshot.content, proposed)
    if not _confirm("Apply this complete hosts-file change?"):
        print("Cancelled; hosts file was not changed.", file=sys.stderr)
        return EXIT_CANCELLED
    try:
        changed = safe_write_hosts_file(path, snapshot, proposed)
    except (OSError, ValueError, ConcurrentUpdateError) as exc:
        print(f"Could not update hosts file {path}: {exc}", file=sys.stderr)
        return EXIT_FAILURE
    print("Hosts file updated." if changed else "No changes to save.")
    return 0


def main(argv: list[str] | None = None) -> int:
    args = parser().parse_args(argv)
    if args.command != "list":
        return _edit(args.file)
    try:
        _, document = _load(args.file)
    except (OSError, ValueError) as exc:
        print(f"Could not read hosts file {args.file}: {exc}", file=sys.stderr)
        return EXIT_FAILURE
    return _list(document, args.search, args.json)


if __name__ == "__main__":
    raise SystemExit(main())
