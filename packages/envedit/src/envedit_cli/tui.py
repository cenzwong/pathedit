"""Small terminal editor for exported environment variables."""

from __future__ import annotations

import curses

from envedit_cli.model import EnvironmentModel, display_value, is_secret_name


class Cancelled(Exception):
    """The user left the editor without saving."""


def _prompt_line(stdscr, label: str, initial: str = "") -> str | None:
    height, width = stdscr.getmaxyx()
    if height < 4 or width < 20:
        return None
    y = height - 2
    value = initial
    curses.curs_set(1)
    try:
        while True:
            stdscr.move(y, 0)
            stdscr.clrtoeol()
            stdscr.addnstr(y, 0, label + value, width - 1)
            stdscr.move(y, min(width - 2, len(label) + len(value)))
            stdscr.refresh()
            key = stdscr.get_wch()
            if key in ("\n", "\r", curses.KEY_ENTER):
                return value
            if key in ("\x1b",):
                return None
            if key in ("\x7f", "\b", curses.KEY_BACKSPACE, 263):
                value = value[:-1]
            elif key == "\x15":
                value = ""
            elif isinstance(key, str) and len(key) == 1 and key.isprintable():
                value += key
    except curses.error:
        return None
    finally:
        curses.curs_set(0)


def _prompt_text(stdscr, label: str, initial: str = "", *, secret: bool = False) -> str | None:
    """Edit text, including newlines; F2 accepts and Escape cancels."""
    height, width = stdscr.getmaxyx()
    if height < 7 or width < 24:
        return None
    lines = initial.split("\n")
    row, column = len(lines) - 1, len(lines[-1])
    curses.curs_set(1)
    try:
        while True:
            stdscr.erase()
            stdscr.addnstr(0, 0, label, width - 1, curses.A_BOLD)
            stdscr.addnstr(1, 0, "Enter inserts a newline · F2 saves · Esc cancels", width - 1)
            visible = max(1, height - 5)
            first_row = max(0, row - visible + 1)
            for screen_row, text_row in enumerate(
                range(first_row, min(len(lines), first_row + visible)), 3
            ):
                shown = (
                    "*" * len(lines[text_row])
                    if secret
                    else "".join("·" if char == "\t" else char for char in lines[text_row])
                )
                stdscr.addnstr(screen_row, 0, shown, width - 1)
            cursor_row = 3 + row - first_row
            cursor_column = min(column, width - 2)
            stdscr.move(min(cursor_row, height - 2), cursor_column)
            stdscr.addnstr(
                height - 1,
                0,
                "Secret values are masked while editing." if secret else "",
                width - 1,
            )
            stdscr.refresh()
            key = stdscr.get_wch()
            if key == curses.KEY_F2:
                return "\n".join(lines)
            if key == "\x1b":
                return None
            if key in ("\n", "\r", curses.KEY_ENTER):
                tail = lines[row][column:]
                lines[row] = lines[row][:column]
                lines.insert(row + 1, tail)
                row += 1
                column = 0
            elif key in ("\x7f", "\b", curses.KEY_BACKSPACE, 263):
                if column:
                    lines[row] = lines[row][: column - 1] + lines[row][column:]
                    column -= 1
                elif row:
                    column = len(lines[row - 1])
                    lines[row - 1] += lines[row]
                    del lines[row]
                    row -= 1
            elif key == "\x15":
                lines[row] = ""
                column = 0
            elif key == curses.KEY_LEFT:
                if column:
                    column -= 1
                elif row:
                    row -= 1
                    column = len(lines[row])
            elif key == curses.KEY_RIGHT:
                if column < len(lines[row]):
                    column += 1
                elif row + 1 < len(lines):
                    row += 1
                    column = 0
            elif key == curses.KEY_UP:
                if row:
                    row -= 1
                    column = min(column, len(lines[row]))
            elif key == curses.KEY_DOWN:
                if row + 1 < len(lines):
                    row += 1
                    column = min(column, len(lines[row]))
            elif key == curses.KEY_HOME:
                column = 0
            elif key == curses.KEY_END:
                column = len(lines[row])
            elif key == curses.KEY_DC:
                if column < len(lines[row]):
                    lines[row] = lines[row][:column] + lines[row][column + 1 :]
                elif row + 1 < len(lines):
                    lines[row] += lines[row + 1]
                    del lines[row + 1]
            elif isinstance(key, str) and len(key) == 1 and key.isprintable():
                lines[row] = lines[row][:column] + key + lines[row][column:]
                column += 1
            elif key == "\t":
                lines[row] = lines[row][:column] + key + lines[row][column:]
                column += 1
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
    try:
        return stdscr.get_wch().lower() == "y"
    except (AttributeError, curses.error):
        return False


def edit(model: EnvironmentModel) -> EnvironmentModel:
    """Return an edited copy; saving is an explicit action in the UI."""
    working = model.clone()
    selected = ""
    filter_text = ""
    reveal_secrets = False
    message = "A add · E edit · U unset · / filter · Z/Y undo/redo · R reveal · S save · Q cancel"

    def draw(stdscr) -> EnvironmentModel:
        nonlocal working, selected, filter_text, reveal_secrets, message
        curses.curs_set(0)
        while True:
            height, width = stdscr.getmaxyx()
            stdscr.erase()
            if height < 8 or width < 32:
                stdscr.addnstr(0, 0, "Terminal too small (need 32 columns × 8 rows).", width - 1)
                stdscr.refresh()
                key = stdscr.get_wch()
                if key in ("q", "Q", "\x1b"):
                    raise Cancelled
                continue
            stdscr.addnstr(0, 0, "EnvEdit · Environment Editor", width - 1, curses.A_BOLD)
            stdscr.addnstr(0, max(0, width - 18), f"{len(working.values)} variables", 17)
            stdscr.addnstr(1, 0, "─" * (width - 1), width - 1)
            list_top, footer = 2, height - 4
            visible = max(1, footer - list_top)
            names = [name for name in working.names if filter_text.casefold() in name.casefold()]
            if names and selected not in names:
                selected = names[0]
            if not names:
                selected = ""
            selected_pos = names.index(selected) if selected else 0
            start = max(0, min(selected_pos - visible + 1, max(0, len(names) - visible)))
            for row, name in enumerate(names[start : start + visible], list_top):
                value = working.get(name)
                assert value is not None
                shown = display_value(name, value, reveal=reveal_secrets)
                label = f"> {name}={shown}" if name == selected else f"  {name}={shown}"
                stdscr.addnstr(
                    row, 0, label, width - 1, curses.A_REVERSE if name == selected else 0
                )
            if not names:
                stdscr.addnstr(list_top, 0, "No matching variables", width - 1, curses.A_DIM)
            stdscr.addnstr(footer, 0, "─" * (width - 1), width - 1)
            diff_count = len(working.changes())
            details = f"{diff_count} pending change(s)"
            if filter_text:
                details += f" · filter: {filter_text}"
            if reveal_secrets:
                details += " · secret values revealed"
            stdscr.addnstr(footer + 1, 0, details, width - 1)
            stdscr.addnstr(height - 1, 0, message, width - 1)
            stdscr.refresh()
            key = stdscr.get_wch()
            if key == curses.KEY_UP:
                if names:
                    selected = names[max(0, selected_pos - 1)]
            elif key == curses.KEY_DOWN:
                if names:
                    selected = names[min(len(names) - 1, selected_pos + 1)]
            elif key in ("a", "A"):
                name = _prompt_line(stdscr, "Variable name: ")
                if name is not None:
                    if not name or name in working.values:
                        message = "Enter a new variable name; use E to change an existing variable."
                    else:
                        value = _prompt_text(
                            stdscr,
                            f"Set {name} (F2 saves; Enter inserts newline)",
                            secret=is_secret_name(name),
                        )
                        if value is not None:
                            try:
                                working.set(name, value)
                                selected = name
                                message = f"Set {name}."
                            except ValueError as exc:
                                message = str(exc)
            elif key in ("e", "E") and selected:
                current = working.get(selected)
                assert current is not None
                secret = is_secret_name(selected)
                safe_to_prefill = all(char.isprintable() or char in "\n\t" for char in current)
                initial = current if safe_to_prefill and not secret else ""
                prompt = f"Edit {selected}"
                if secret:
                    prompt += " (current value hidden; type replacement)"
                elif not safe_to_prefill:
                    prompt += " (current value contains control characters; type replacement)"
                value = _prompt_text(
                    stdscr,
                    prompt,
                    initial,
                    secret=secret,
                )
                if value is not None:
                    working.set(selected, value)
                    message = f"Updated {selected}."
            elif key in ("u", "U") and selected:
                if _confirm(stdscr, f"Unset {selected}?"):
                    working.unset(selected)
                    selected = ""
                    message = "Unset variable."
            elif key == "/":
                value = _prompt_line(stdscr, "Filter variable names: ", filter_text)
                if value is not None:
                    filter_text = value
                    message = "Filter updated."
            elif key in ("c", "C"):
                filter_text = ""
                message = "Filter cleared."
            elif key in ("z", "Z", "\x1a"):
                if working.undo():
                    selected = selected if selected in working.values else ""
                    message = "Undid last change."
            elif key in ("y", "Y", "\x19"):
                if working.redo():
                    selected = selected if selected in working.values else ""
                    message = "Redid change."
            elif key in ("r", "R"):
                reveal_secrets = not reveal_secrets
                message = "Secret values revealed." if reveal_secrets else "Secret values hidden."
            elif key in ("s", "S"):
                return working
            elif key == "?":
                message = (
                    "Arrows select · A add · E edit · U unset · / filter · C clear · "
                    "Z/Y undo/redo · R reveal · S save · Q cancel"
                )
            elif key in ("q", "Q", "\x1b"):
                if not working.changes() or _confirm(stdscr, "Discard unsaved changes?"):
                    raise Cancelled

    return curses.wrapper(draw)
