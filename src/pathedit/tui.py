"""Small curses editor for ordered PATH entries."""

from __future__ import annotations

import curses
import os
from pathlib import Path

from pathedit.model import PathModel, entry_status


class Cancelled(Exception):
    pass


def _prompt(stdscr, label: str, initial: str = "") -> str | None:
    height, width = stdscr.getmaxyx()
    if height < 4 or width < 24:
        return None
    y = height - 2
    stdscr.move(y, 0)
    stdscr.clrtoeol()
    value = initial
    curses.curs_set(1)
    try:
        while True:
            stdscr.move(y, 0)
            stdscr.clrtoeol()
            stdscr.addnstr(y, 0, label + value, max(1, width - 1))
            stdscr.move(y, min(width - 2, len(label) + len(value)))
            stdscr.refresh()
            key = stdscr.get_wch()
            if key in ("\n", "\r", curses.KEY_ENTER):
                return value
            if key in ("\x1b",):
                return None
            if key in ("\x7f", "\b", curses.KEY_BACKSPACE, 263):
                value = value[:-1]
            elif key == "\t":
                value = _complete_directory(value)
            elif isinstance(key, str) and len(key) == 1 and key.isprintable():
                value += key
    except curses.error:
        return None
    finally:
        curses.curs_set(0)


def _complete_directory(value: str) -> str:
    parent, prefix = os.path.split(value)
    directory = Path(parent or ".").expanduser()
    try:
        names = sorted(item.name for item in directory.iterdir() if item.name.startswith(prefix))
    except OSError:
        return value
    if not names:
        return value
    common = os.path.commonprefix(names)
    name = names[0] if len(names) == 1 else common
    completed = os.path.join(parent, name) if parent else name
    if len(names) == 1 and (directory / name).is_dir():
        completed += os.sep
    return completed


def _confirm(stdscr, message: str) -> bool:
    height, width = stdscr.getmaxyx()
    y = max(0, height - 2)
    stdscr.move(y, 0)
    stdscr.clrtoeol()
    stdscr.addnstr(y, 0, f"{message} [y/N]", max(1, width - 1))
    stdscr.refresh()
    return stdscr.getkey().lower() == "y"


def edit(model: PathModel, *, persist: bool = False) -> tuple[PathModel, bool]:
    """Return the edited model and whether persistent saving was requested."""
    working = model.clone()
    selected = 0
    persist_requested = persist
    filter_text = ""
    undo_stack: list[PathModel] = []
    redo_stack: list[PathModel] = []
    message = (
        "↑↓ select  A/E/D edit  K/J reorder  U dedupe  / search  Z/Y undo/redo  S save  Q cancel"
    )

    def draw(stdscr) -> tuple[PathModel, bool]:
        nonlocal working, selected, persist_requested, message, filter_text
        curses.curs_set(0)
        while True:
            height, width = stdscr.getmaxyx()
            stdscr.erase()
            if height < 8 or width < 32:
                stdscr.addnstr(
                    0, 0, "Terminal too small (need 32 columns × 8 rows).", max(width - 1, 1)
                )
                stdscr.refresh()
                key = stdscr.getkey()
                if key in ("q", "Q", "KEY_EXIT", "\x1b"):
                    raise Cancelled
                continue
            stdscr.addnstr(0, 0, "PathEdit · PATH Editor", width - 1, curses.A_BOLD)
            stdscr.addnstr(0, max(0, width - 14), f"{len(working.entries)} entries", 13)
            stdscr.addnstr(1, 0, "─" * (width - 1), width - 1)
            list_top, footer = 2, height - 4
            visible = max(1, footer - list_top)
            indices = [
                i
                for i, entry in enumerate(working.entries)
                if filter_text.casefold() in entry.value.casefold()
            ]
            if indices and selected not in indices:
                selected = indices[0]
            if not indices:
                selected = 0
            selected_pos = indices.index(selected) if indices else 0
            start = max(0, min(selected_pos - visible + 1, max(0, len(indices) - visible)))
            for row, i in enumerate(indices[start : start + visible], list_top):
                entry = working.entries[i].value
                seen: set[str] = set()
                for earlier in working.entries[:i]:
                    seen.add(earlier.value)
                status = entry_status(entry, seen)
                marker = ">" if i == selected else " "
                label = f"{marker} {i + 1:02d}  {entry or '<empty>'}"
                status_label = f" {status}"
                available = max(1, width - len(status_label) - 2)
                stdscr.addnstr(
                    row, 0, label, available, curses.A_REVERSE if i == selected else curses.A_NORMAL
                )
                stdscr.addnstr(
                    row,
                    min(width - len(status_label) - 1, available),
                    status_label,
                    len(status_label),
                    curses.A_DIM,
                )
            if not indices:
                stdscr.addnstr(list_top, 0, "No matching entries", width - 1, curses.A_DIM)
            stdscr.addnstr(footer, 0, "─" * (width - 1), width - 1)
            duplicates = len(working.entries) - len(dict.fromkeys(e.value for e in working.entries))
            missing = sum(
                1 for i, e in enumerate(working.entries) if e.value and not os.path.isdir(e.value)
            )
            stdscr.addnstr(
                footer + 1,
                0,
                f"{duplicates} duplicate · {missing} missing · {len(undo_stack)} undo steps"
                + (f" · search: {filter_text}" if filter_text else ""),
                width - 1,
            )
            stdscr.addnstr(height - 1, 0, message, width - 1)
            stdscr.refresh()
            key = stdscr.getkey()
            before = working.clone()
            if key == "KEY_UP":
                if indices:
                    selected = indices[max(0, selected_pos - 1)]
            elif key == "KEY_DOWN":
                if indices:
                    selected = indices[min(len(indices) - 1, selected_pos + 1)]
            elif key in ("a", "A"):
                value = _prompt(stdscr, "Add directory: ")
                if value is not None:
                    try:
                        working.add(value)
                        selected = len(working.entries) - 1
                        message = "Added."
                    except ValueError as exc:
                        message = str(exc)
            elif key in ("e", "E") and working.entries:
                value = _prompt(stdscr, "Edit directory: ", working.entries[selected].value)
                if value is not None:
                    try:
                        working.edit(selected, value)
                        message = "Updated."
                    except ValueError as exc:
                        message = str(exc)
            elif key in ("d", "D") and working.entries:
                working.remove(selected)
                selected = min(selected, max(0, len(working.entries) - 1))
                message = "Removed entry."
            elif key in ("k", "K") and selected > 0:
                working.move(selected, selected - 1)
                selected -= 1
            elif key in ("j", "J") and selected + 1 < len(working.entries):
                working.move(selected, selected + 1)
                selected += 1
            elif key in ("u", "U"):
                count = working.deduplicate()
                selected = min(selected, max(0, len(working.entries) - 1))
                message = f"Removed {count} duplicate entr{'y' if count == 1 else 'ies'}."
            elif key in ("x", "X"):
                indices = working.missing_indices()
                if indices and _confirm(
                    stdscr,
                    f"Remove {len(indices)} missing entr{'y' if len(indices) == 1 else 'ies'}?",
                ):
                    working.entries = [
                        e for i, e in enumerate(working.entries) if i not in set(indices)
                    ]
                    selected = min(selected, max(0, len(working.entries) - 1))
            elif key == "/":
                value = _prompt(stdscr, "Search PATH: ", filter_text)
                if value is not None:
                    filter_text = value
                    message = f"Showing entries matching {filter_text!r}."
            elif key in ("c", "C"):
                filter_text = ""
                message = "Search cleared."
            elif key in ("z", "Z", "\x1a"):
                if undo_stack:
                    redo_stack.append(working.clone())
                    working = undo_stack.pop()
                    selected = min(selected, max(0, len(working.entries) - 1))
                    message = "Undid last change."
            elif key in ("y", "Y", "\x19"):
                if redo_stack:
                    undo_stack.append(working.clone())
                    working = redo_stack.pop()
                    selected = min(selected, max(0, len(working.entries) - 1))
                    message = "Redid change."
            elif key in ("s", "S"):
                return working, persist_requested
            elif key in ("p", "P"):
                persist_requested = True
                return working, True
            elif key in ("?",):
                message = (
                    "Arrows select · A/E/D edit · K/J reorder · U dedupe · X clean · "
                    "/ search · C clear · Z/Y undo/redo · S save · P persist · Q cancel"
                )
            elif key in ("q", "Q", "\x1b"):
                if _confirm(stdscr, "Discard unsaved changes?"):
                    raise Cancelled
            if key in ("a", "A", "e", "E", "d", "D", "k", "K", "j", "J", "u", "U", "x", "X"):
                if working.serialize() != before.serialize():
                    undo_stack.append(before)
                    redo_stack.clear()

    return curses.wrapper(draw)
