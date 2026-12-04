"""Versioned NUL-delimited records for parent-shell updates."""

from __future__ import annotations

import os
from collections.abc import Iterable

from envedit_cli.model import EnvironmentChange, validate_name

MAGIC = b"ENVEDIT/1\0"
_RECORD_FIELDS = 5
_VALID_STATUSES = {0, 3}


def encode_result(changes: Iterable[EnvironmentChange], status: int = 0) -> bytes:
    """Encode changes without shell syntax; environment values cannot contain NUL."""
    if status not in _VALID_STATUSES:
        raise ValueError("Unsupported EnvEdit transport status.")
    rows: list[bytes] = [MAGIC]
    collected = list(changes)
    if status != 0 and collected:
        raise ValueError("A cancelled result cannot contain changes.")
    seen_names: set[str] = set()
    for change in collected:
        validate_name(change.name)
        if change.name in seen_names:
            raise ValueError("A transport cannot change the same variable more than once.")
        seen_names.add(change.name)
        old_set = change.old_value is not None
        if change.old_value == change.new_value:
            raise ValueError("A transport change must change the variable state.")
        operation = b"U" if change.new_value is None else b"S"
        fields = (
            operation,
            os.fsencode(change.name),
            b"1" if old_set else b"0",
            b"" if change.old_value is None else os.fsencode(change.old_value),
            b"" if change.new_value is None else os.fsencode(change.new_value),
        )
        if any(b"\0" in field for field in fields):
            raise ValueError("Environment names and values cannot contain null characters.")
        rows.extend(field + b"\0" for field in fields)
    end_fields = (b"END", str(status).encode("ascii"), b"", b"", b"")
    rows.extend(field + b"\0" for field in end_fields)
    return b"".join(rows)


def decode_result(payload: bytes) -> tuple[list[EnvironmentChange], int]:
    """Strictly decode a complete protocol result; reject partial or malformed streams."""
    if not payload.startswith(MAGIC):
        raise ValueError("Invalid EnvEdit transport header.")
    fields = payload[len(MAGIC) :].split(b"\0")
    if not fields or fields[-1] != b"":
        raise ValueError("Incomplete EnvEdit transport record.")
    fields.pop()
    if len(fields) < _RECORD_FIELDS or len(fields) % _RECORD_FIELDS:
        raise ValueError("Malformed EnvEdit transport record.")
    changes: list[EnvironmentChange] = []
    seen_names: set[str] = set()
    status: int | None = None
    for offset in range(0, len(fields), _RECORD_FIELDS):
        operation, raw_name, raw_old_set, raw_old, raw_new = fields[
            offset : offset + _RECORD_FIELDS
        ]
        if operation == b"END":
            if offset != len(fields) - _RECORD_FIELDS or raw_old_set or raw_old or raw_new:
                raise ValueError("Invalid EnvEdit transport terminator.")
            if raw_name not in {b"0", b"3"}:
                raise ValueError("Unsupported EnvEdit transport status.")
            status = int(raw_name)
            break
        if operation not in {b"S", b"U"} or raw_old_set not in {b"0", b"1"}:
            raise ValueError("Invalid EnvEdit transport operation.")
        try:
            name = os.fsdecode(raw_name)
            old_value = os.fsdecode(raw_old) if raw_old_set == b"1" else None
            new_value = os.fsdecode(raw_new) if operation == b"S" else None
        except (UnicodeError, ValueError) as exc:
            raise ValueError("Invalid encoding in EnvEdit transport.") from exc
        validate_name(name)
        if name in seen_names:
            raise ValueError("The transport contains a duplicate variable name.")
        seen_names.add(name)
        if raw_old_set == b"0" and raw_old:
            raise ValueError("An unset original value must be empty.")
        if operation == b"U" and raw_new:
            raise ValueError("An unset operation must have an empty new value.")
        if old_value == new_value and raw_old_set == (b"1" if operation == b"S" else b"0"):
            raise ValueError("The transport contains a no-op change.")
        changes.append(EnvironmentChange(name, old_value, new_value))
    if status is None:
        raise ValueError("EnvEdit transport has no terminator.")
    if status != 0 and changes:
        raise ValueError("A cancelled result cannot contain changes.")
    return changes, status


def write_result(fd: int, changes: Iterable[EnvironmentChange], status: int = 0) -> None:
    """Write a complete result, handling short writes."""
    view = memoryview(encode_result(changes, status))
    while view:
        try:
            written = os.write(fd, view)
        except InterruptedError:
            continue
        if written <= 0:
            raise OSError("Could not write EnvEdit transport.")
        view = view[written:]
