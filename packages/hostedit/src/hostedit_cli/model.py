"""Line-preserving hosts-file parsing and editing primitives."""

from __future__ import annotations

import ipaddress
import re
from dataclasses import dataclass

_LINE_ENDING = re.compile(r"\r\n|\n|\r")
_TOKEN = re.compile(r"\S+")


@dataclass(frozen=True)
class HostEntry:
    address: str
    names: tuple[str, ...]
    comment: str = ""

    def __post_init__(self) -> None:
        validate_address(self.address)
        if not self.names:
            raise ValueError("Add a canonical host name.")
        for name in self.names:
            validate_hostname(name)
        if "\n" in self.comment or "\r" in self.comment:
            raise ValueError("A comment must stay on one line.")

    @property
    def canonical_name(self) -> str:
        return self.names[0]

    @property
    def aliases(self) -> tuple[str, ...]:
        return self.names[1:]


@dataclass(frozen=True)
class HostsLine:
    content: str
    ending: str
    entry: HostEntry | None = None
    prefix: str = ""

    def render(self) -> str:
        return self.content + self.ending


def validate_address(value: str) -> None:
    if not value or any(char.isspace() for char in value) or "%" in value:
        raise ValueError("Enter an IPv4 or IPv6 address literal without whitespace or a zone ID.")
    try:
        ipaddress.ip_address(value)
    except ValueError as exc:
        raise ValueError(f"Not a valid IPv4 or IPv6 address: {value!r}.") from exc


def validate_hostname(value: str) -> None:
    if not value:
        raise ValueError("Host names cannot be empty.")
    if any(char.isspace() or char == "#" or ord(char) < 32 or ord(char) == 127 for char in value):
        raise ValueError("Host names cannot contain whitespace, comment delimiters, or controls.")


def _parse_line(content: str, ending: str) -> HostsLine:
    hash_index = content.find("#")
    region_end = hash_index if hash_index >= 0 else len(content)
    region = content[:region_end]
    body = region.rstrip()
    suffix = content[len(body) :]
    tokens = list(_TOKEN.finditer(body))
    if len(tokens) < 2:
        return HostsLine(content, ending)

    address = tokens[0].group()
    names = tuple(token.group() for token in tokens[1:])
    try:
        entry = HostEntry(address, names, suffix)
    except ValueError:
        return HostsLine(content, ending)
    return HostsLine(content, ending, entry, body[: tokens[0].start()])


class HostsDocument:
    """A hosts file whose untouched lines serialize byte-for-byte unchanged."""

    def __init__(self, lines: list[HostsLine] | None = None) -> None:
        self.lines = list(lines or [])

    @classmethod
    def from_text(cls, text: str) -> HostsDocument:
        lines: list[HostsLine] = []
        start = 0
        for match in _LINE_ENDING.finditer(text):
            lines.append(_parse_line(text[start : match.start()], match.group()))
            start = match.end()
        if start < len(text):
            lines.append(_parse_line(text[start:], ""))
        return cls(lines)

    @classmethod
    def from_bytes(cls, content: bytes) -> HostsDocument:
        return cls.from_text(content.decode("utf-8", errors="surrogateescape"))

    def to_text(self) -> str:
        return "".join(line.render() for line in self.lines)

    def to_bytes(self) -> bytes:
        return self.to_text().encode("utf-8", errors="surrogateescape")

    def entry_rows(self) -> list[tuple[int, HostEntry]]:
        return [
            (index, line.entry) for index, line in enumerate(self.lines) if line.entry is not None
        ]

    def search(self, query: str) -> list[int]:
        if not query:
            return list(range(len(self.lines)))
        needle = query.casefold()
        return [
            index for index, line in enumerate(self.lines) if needle in line.render().casefold()
        ]

    def duplicate_names(self) -> dict[str, tuple[int, ...]]:
        locations: dict[str, list[int]] = {}
        for index, entry in self.entry_rows():
            for name in entry.names:
                locations.setdefault(name.casefold(), []).append(index)
        return {
            name: tuple(dict.fromkeys(indices))
            for name, indices in locations.items()
            if len(indices) > 1
        }

    def duplicate_names_for_line(self, line_index: int) -> tuple[str, ...]:
        duplicates = self.duplicate_names()
        line = self.lines[line_index]
        if line.entry is None:
            return ()
        return tuple(name for name in line.entry.names if name.casefold() in duplicates)

    def add_entry(self, entry: HostEntry) -> int:
        # Revalidate even though the dataclass validates on construction, since
        # callers may pass compatible subclasses or values reconstructed later.
        HostEntry(entry.address, entry.names, entry.comment)
        ending = self._preferred_ending()
        if self.lines and not self.lines[-1].ending:
            self.lines[-1] = HostsLine(
                self.lines[-1].content,
                ending,
                self.lines[-1].entry,
                self.lines[-1].prefix,
            )
            new_ending = ""
        else:
            new_ending = ending
        line = self._line_for_entry(entry, new_ending)
        self.lines.append(line)
        return len(self.lines) - 1

    def edit_entry(self, line_index: int, entry: HostEntry) -> None:
        HostEntry(entry.address, entry.names, entry.comment)
        current = self.lines[line_index]
        if current.entry is None:
            raise ValueError("Only a parsed hosts entry can be edited.")
        self.lines[line_index] = self._line_for_entry(
            entry,
            current.ending,
            prefix=current.prefix,
        )

    def remove_entry(self, line_index: int) -> HostsLine:
        if self.lines[line_index].entry is None:
            raise ValueError("Only a parsed hosts entry can be removed.")
        return self.lines.pop(line_index)

    def clone(self) -> HostsDocument:
        return HostsDocument.from_text(self.to_text())

    def _preferred_ending(self) -> str:
        return next((line.ending for line in self.lines if line.ending), "\n")

    @staticmethod
    def _line_for_entry(
        entry: HostEntry,
        ending: str,
        *,
        prefix: str = "",
    ) -> HostsLine:
        content = prefix + entry.address + " " + " ".join(entry.names) + entry.comment
        return HostsLine(content, ending, entry, prefix)
