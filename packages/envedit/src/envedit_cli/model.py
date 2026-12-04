"""Environment snapshot, validation, and change tracking."""

from __future__ import annotations

import re
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Final

_NAME: Final = re.compile(r"[A-Za-z_][A-Za-z0-9_]*\Z")
_SECRET_NAME: Final = re.compile(
    r"password|passwd|secret|token|credential|authorization|session|cookie|jwt|bearer|"
    r"api[_-]?key|private[_-]?key|(?:^|[_-])key(?:$|[_-])|(?:^|[_-])pwd(?:$|[_-])|"
    r"(?:^|[_-])(?:url|dsn)(?:$|[_-])",
    re.IGNORECASE,
)
_INTERNAL_NAMES: Final = frozenset({"ENVEDIT_SHELL_INTEGRATION", "ENVEDIT_RC_FILE"})
_INTERNAL_PREFIX: Final = "__ENVEDIT_INTERNAL_"


@dataclass(frozen=True, slots=True)
class EnvironmentChange:
    """One change from the original snapshot; ``None`` means unset."""

    name: str
    old_value: str | None
    new_value: str | None

    @property
    def action(self) -> str:
        return "unset" if self.new_value is None else "set"


def valid_name(name: str) -> bool:
    """Return whether a name can be assigned by the supported shells."""
    return bool(_NAME.fullmatch(name))


def is_secret_name(name: str) -> bool:
    """Use a conservative name heuristic; callers should still allow explicit reveal."""
    return bool(_SECRET_NAME.search(name))


def display_value(name: str, value: str, *, reveal: bool = False) -> str:
    """Format a value without allowing multiline or control text to alter the listing."""
    if is_secret_name(name) and not reveal:
        return "<redacted>"
    return "<empty>" if value == "" else repr(value)


class EnvironmentModel:
    """An editable snapshot of valid exported shell variables.

    Values are not normalized. Missing keys and keys with an empty string remain distinct.
    """

    def __init__(self, values: Mapping[str, str] | None = None) -> None:
        source = {} if values is None else values
        self.original = {
            name: value
            for name, value in source.items()
            if valid_name(name)
            and name not in _INTERNAL_NAMES
            and not name.startswith(_INTERNAL_PREFIX)
        }
        self.values = self.original.copy()
        self._undo: list[dict[str, str]] = []
        self._redo: list[dict[str, str]] = []

    @classmethod
    def from_environment(cls, environ: Mapping[str, str] | None = None) -> EnvironmentModel:
        """Snapshot exported variables from the current process environment."""
        import os

        return cls(os.environ if environ is None else environ)

    @property
    def names(self) -> list[str]:
        return sorted(self.values, key=str.casefold)

    def get(self, name: str) -> str | None:
        return self.values.get(name)

    def set(self, name: str, value: str) -> None:
        validate_name(name)
        if "\0" in value:
            raise ValueError("Environment values cannot contain a null character.")
        if self.values.get(name) == value and name in self.values:
            return
        self._remember()
        self.values[name] = value

    def unset(self, name: str) -> bool:
        validate_name(name)
        if name not in self.values:
            return False
        self._remember()
        del self.values[name]
        return True

    def changes(self) -> list[EnvironmentChange]:
        """Return the sorted difference from the original environment."""
        names = self.original.keys() | self.values.keys()
        result = []
        for name in sorted(names, key=str.casefold):
            old = self.original.get(name)
            new = self.values.get(name)
            if old != new or (name in self.original) != (name in self.values):
                result.append(EnvironmentChange(name, old, new))
        return result

    def undo(self) -> bool:
        if not self._undo:
            return False
        self._redo.append(self.values.copy())
        self.values = self._undo.pop()
        return True

    def redo(self) -> bool:
        if not self._redo:
            return False
        self._undo.append(self.values.copy())
        self.values = self._redo.pop()
        return True

    def clone(self) -> EnvironmentModel:
        clone = EnvironmentModel(self.original)
        clone.values = self.values.copy()
        clone._undo = [snapshot.copy() for snapshot in self._undo]
        clone._redo = [snapshot.copy() for snapshot in self._redo]
        return clone

    def _remember(self) -> None:
        self._undo.append(self.values.copy())
        self._redo.clear()


def validate_name(name: str) -> None:
    if not valid_name(name):
        raise ValueError("Variable names must match [A-Za-z_][A-Za-z0-9_]*.")
    if name in _INTERNAL_NAMES or name.startswith(_INTERNAL_PREFIX):
        raise ValueError("This variable name is reserved for EnvEdit shell integration.")
