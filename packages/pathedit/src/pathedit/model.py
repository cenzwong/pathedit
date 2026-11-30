"""PATH parsing and ordered editing primitives."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class PathEntry:
    value: str


class PathModel:
    """An editable PATH value, preserving order and exact entry spelling."""

    def __init__(self, entries: list[str] | None = None, *, was_set: bool = True) -> None:
        self.entries = [PathEntry(value) for value in (entries or [])]
        self.was_set = was_set

    @classmethod
    def from_environment(cls, environ: dict[str, str] | None = None) -> PathModel:
        source = os.environ if environ is None else environ
        raw = source.get("PATH")
        return cls(raw.split(os.pathsep) if raw is not None else [], was_set=raw is not None)

    def add(self, value: str, index: int | None = None) -> None:
        validate_new_entry(value)
        entry = PathEntry(value)
        if index is None:
            self.entries.append(entry)
        else:
            self.entries.insert(index, entry)
        self.was_set = True

    def remove(self, index: int) -> PathEntry:
        return self.entries.pop(index)

    def remove_value(self, value: str) -> int:
        previous = len(self.entries)
        self.entries = [entry for entry in self.entries if entry.value != value]
        return previous - len(self.entries)

    def edit(self, index: int, value: str) -> None:
        validate_new_entry(value)
        self.entries[index] = PathEntry(value)

    def move(self, source: int, destination: int) -> None:
        entry = self.entries.pop(source)
        self.entries.insert(destination, entry)

    def deduplicate(self) -> int:
        seen: set[str] = set()
        unique: list[PathEntry] = []
        for entry in self.entries:
            if entry.value not in seen:
                seen.add(entry.value)
                unique.append(entry)
        removed = len(self.entries) - len(unique)
        self.entries = unique
        return removed

    def missing_indices(self) -> list[int]:
        return [
            i
            for i, entry in enumerate(self.entries)
            if entry.value and not Path(entry.value).is_dir()
        ]

    def serialize(self) -> str:
        return os.pathsep.join(entry.value for entry in self.entries)

    def clone(self) -> PathModel:
        return PathModel([entry.value for entry in self.entries], was_set=self.was_set)


def validate_new_entry(value: str) -> None:
    if os.pathsep in value:
        raise ValueError(f"A PATH entry cannot contain the path separator {os.pathsep!r}.")
    if any(ord(char) == 0 or ord(char) < 32 or ord(char) == 127 for char in value):
        raise ValueError("A PATH entry cannot contain null or control characters.")


def validate_serialized_path(value: str) -> None:
    if "\n" in value or "\r" in value:
        raise ValueError("PATH cannot contain newline or carriage-return characters.")


def entry_status(value: str, seen: set[str]) -> str:
    if value in seen:
        return "DUPLICATE"
    seen.add(value)
    if value == "":
        return "EMPTY"
    path = Path(value)
    if not path.is_absolute():
        return "RELATIVE"
    if not path.exists():
        return "MISSING"
    if not path.is_dir():
        return "INVALID"
    if is_dynamic_entry(value):
        return "DYNAMIC?"
    return "OK"


def is_dynamic_entry(value: str) -> bool:
    normalized = f"/{value.strip('/').lower()}/"
    markers = (
        "/mise/",
        "/.cache/uv/",
        "/.venv/",
        "/venv/",
        "/.conda/",
        "/conda/",
        "/.pyenv/",
        "/.nvm/",
        "/.direnv/",
        "/envs/",
    )
    return any(marker in normalized for marker in markers)
