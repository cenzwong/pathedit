"""Small curses editor for staged hosts-file changes."""

from __future__ import annotations

import curses

from hostedit_cli.model import HostEntry, HostsDocument, validate_hostname


class Cancelled(Exception):
    """The user chose not to continue editing."""


def _prompt(stdscr, label: str, initial: str = "") -> str | None:
    height, width = stdscr.getmaxyx()
    if height < 4 or width < 24:
        return None
    y = height - 2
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
            elif isinstance(key, str) and len(key) == 1 and key.isprintable():
                value += key
    except curses.error:
        return None
    finally:
        curses.curs_set(0)


def _confirm(stdscr, message: str) -> bool:
    height, width = stdscr.getmaxyx()
    y = max(0, height - 2)
    stdscr.move(y, 0)
    stdscr.clrtoeol()
    stdscr.addnstr(y, 0, f"{message} [y/N]", max(1, width - 1))
    stdscr.refresh()
    return stdscr.getkey().lower() == "y"


def _comment_text(comment: str) -> str:
    return comment.strip().removeprefix("#").strip()


def _format_comment(value: str) -> str:
    text = value.strip()
    if not text:
        return ""
    if text.startswith("#"):
        text = text[1:].strip()
    return f" # {text}" if text else " #"


def _prompt_entry(stdscr, previous: HostEntry | None = None) -> HostEntry | None:
    address = _prompt(stdscr, "IPv4/IPv6 address: ", previous.address if previous else "")
    if address is None:
        return None
    canonical = _prompt(
        stdscr,
        "Canonical host name: ",
        previous.canonical_name if previous else "",
    )
    if canonical is None:
        return None
    aliases = _prompt(
        stdscr,
        "Aliases (space separated): ",
        " ".join(previous.aliases) if previous else "",
    )
    if aliases is None:
        return None
    comment = _prompt(
        stdscr,
        "Comment (empty clears): ",
        _comment_text(previous.comment) if previous else "",
    )
    if comment is None:
        return None
    for name in (canonical, *aliases.split()):
        validate_hostname(name)
    return HostEntry(address, (canonical, *aliases.split()), _format_comment(comment))


def edit(document: HostsDocument) -> HostsDocument:
    """Return a staged document; the caller owns preview and final confirmation."""
    working = document.clone()
    selected = next((index for index, line in enumerate(working.lines) if line.entry), 0)
    filter_text = ""
    message = "↑↓ select  A add  E edit  D remove  / search  C clear  S preview/save  Q cancel"

    def draw(stdscr) -> HostsDocument:
        nonlocal working, selected, filter_text, message
        curses.curs_set(0)
        while True:
            height, width = stdscr.getmaxyx()
            stdscr.erase()
            if height < 8 or width < 36:
                stdscr.addnstr(0, 0, "Terminal too small (need 36 columns × 8 rows).", width - 1)
                stdscr.refresh()
                if stdscr.getkey() in ("q", "Q", "KEY_EXIT", "\x1b"):
                    raise Cancelled
                continue

            stdscr.addnstr(0, 0, "HostEdit · Hosts File Editor", width - 1, curses.A_BOLD)
            stdscr.addnstr(0, max(0, width - 16), f"{len(working.lines)} lines", 15)
            stdscr.addnstr(1, 0, "─" * (width - 1), width - 1)
            list_top, footer = 2, height - 4
            visible = max(1, footer - list_top)
            indices = working.search(filter_text)
            if indices and selected not in indices:
                selected = indices[0]
            if not indices:
                selected = 0
            selected_pos = indices.index(selected) if indices else 0
            start = max(0, min(selected_pos - visible + 1, max(0, len(indices) - visible)))
            for row, line_index in enumerate(indices[start : start + visible], list_top):
                line = working.lines[line_index]
                duplicate_names = working.duplicate_names_for_line(line_index)
                marker = ">" if line_index == selected else " "
                label = f"{marker} {line_index + 1:04d}  {line.content or '<blank line>'}"
                if duplicate_names:
                    label += "  [DUPLICATE: " + ", ".join(dict.fromkeys(duplicate_names)) + "]"
                style = curses.A_REVERSE if line_index == selected else curses.A_NORMAL
                if line.entry is None:
                    style |= curses.A_DIM
                stdscr.addnstr(row, 0, label, width - 1, style)
            if not indices:
                stdscr.addnstr(list_top, 0, "No matching lines", width - 1, curses.A_DIM)
            stdscr.addnstr(footer, 0, "─" * (width - 1), width - 1)
            stdscr.addnstr(
                footer + 1,
                0,
                f"{len(working.duplicate_names())} duplicate host name(s)"
                + (f" · search: {filter_text}" if filter_text else ""),
                width - 1,
            )
            stdscr.addnstr(height - 1, 0, message, width - 1)
            stdscr.refresh()
            key = stdscr.getkey()
            if key == "KEY_UP":
                if indices:
                    selected = indices[max(0, selected_pos - 1)]
            elif key == "KEY_DOWN":
                if indices:
                    selected = indices[min(len(indices) - 1, selected_pos + 1)]
            elif key in ("a", "A"):
                try:
                    entry = _prompt_entry(stdscr)
                    if entry is not None:
                        selected = working.add_entry(entry)
                        names = working.duplicate_names_for_line(selected)
                        message = (
                            "Added; duplicate names: " + ", ".join(names) if names else "Added."
                        )
                except ValueError as exc:
                    message = str(exc)
            elif key in ("e", "E"):
                if not indices or working.lines[selected].entry is None:
                    message = "Select a parsed hosts entry to edit."
                else:
                    try:
                        entry = _prompt_entry(stdscr, working.lines[selected].entry)
                        if entry is not None:
                            working.edit_entry(selected, entry)
                            names = working.duplicate_names_for_line(selected)
                            message = (
                                "Updated; duplicate names: " + ", ".join(names)
                                if names
                                else "Updated."
                            )
                    except ValueError as exc:
                        message = str(exc)
            elif key in ("d", "D"):
                if not indices or working.lines[selected].entry is None:
                    message = "Select a parsed hosts entry to remove."
                else:
                    working.remove_entry(selected)
                    selected = min(selected, max(0, len(working.lines) - 1))
                    message = "Removed the selected line; other duplicate names were not changed."
            elif key == "/":
                value = _prompt(stdscr, "Search hosts file: ", filter_text)
                if value is not None:
                    filter_text = value
                    message = f"Showing lines matching {filter_text!r}."
            elif key in ("c", "C"):
                filter_text = ""
                message = "Search cleared."
            elif key in ("s", "S"):
                return working
            elif key in ("?",):
                message = (
                    "Arrows select · A add · E edit selected line · D remove selected line · "
                    "/ search · C clear · S preview/save · Q cancel"
                )
            elif key in ("q", "Q", "\x1b"):
                if working.to_bytes() == document.to_bytes() or _confirm(
                    stdscr, "Discard staged changes?"
                ):
                    raise Cancelled

    return curses.wrapper(draw)
