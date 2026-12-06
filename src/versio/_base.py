# SPDX-FileCopyrightText: 2013 Roy Wright
# SPDX-FileCopyrightText: 2026 Roy Wright
#
# SPDX-License-Identifier: MIT

"""The abstract version scheme and helpers shared by the concrete schemes."""

from __future__ import annotations

import re
from abc import ABC, abstractmethod
from collections.abc import Sequence
from typing import Any, TypeVar

from versio.errors import BumpError

#: The parts of a parsed version, one string (or None for an absent part) per field.
Parts = Sequence[str | None]

#: A comparison key: versions compare (and hash) by their keys.
Key = tuple[Any, ...]

T = TypeVar("T")

_TOKEN_RE = re.compile(r"(\d+)|([^\d.]+)", re.ASCII)


def natural_key(text: str) -> Key:
    """Split text into a key where runs of digits compare as integers.

    Each token is ``(1, int)`` for digits or ``(2, str)`` for other text, so numbers and
    text never compare directly (which would raise TypeError). Dots only separate tokens.
    Trailing zeros of an all-numeric text are dropped, so "1.0" and "1.0.0" have equal keys.

    Examples:
        "rc10" -> ((2, "rc"), (1, 10))
        "1.2.0" -> ((1, 1), (1, 2))
    """
    tokens = [_token(match) for match in _TOKEN_RE.finditer(text)]
    if all(kind == 1 for kind, _ in tokens):
        tokens = strip_trailing(tokens, (1, 0))
    return tuple(tokens)


def _token(match: re.Match[str]) -> tuple[int, int | str]:
    digits, other = match.groups()
    return (2, other) if digits is None else (1, int(digits))


def strip_trailing(items: Sequence[T], value: T) -> list[T]:
    """The items without the trailing items equal to value."""
    result = list(items)
    while result and result[-1] == value:
        result.pop()
    return result


def to_int(text: str | None) -> int:
    """Convert a version part to an integer, where an absent part is 0."""
    if not text:
        return 0
    if not text.isascii() or not text.isdigit():
        msg = f'Can not bump the non-numeric version part "{text}"'
        raise BumpError(msg)
    return int(text)


def bump_numbers(numbers: Sequence[int], index: int) -> list[int]:
    """Increment numbers[index] and zero the numbers to its right.

    An index past the end extends the numbers with zeros first, so bumping index 2 of
    [1, 2] gives [1, 2, 1].
    """
    result = list(numbers)
    if index >= len(result):
        result += [0] * (index + 1 - len(result))
    if index < -len(result):
        msg = f"Index {index} is out of range for {len(result)} numbers"
        raise BumpError(msg)
    position = index % len(result)
    result[position] += 1
    result[position + 1 :] = [0] * (len(result) - position - 1)
    return result


def bump_sequence(parts: Parts, sequence: int, clear_value: str | None) -> list[str | None]:
    """Increment the numeric part at the zero based position, clearing the parts to its right.

    Parts are added (set to clear_value) when the position is past the end.
    """
    result = list(parts)
    result += [clear_value] * (sequence + 1 - len(result))
    result[sequence] = str(to_int(result[sequence]) + 1)
    result[sequence + 1 :] = [clear_value] * (len(result) - sequence - 1)
    return result


class AVersionScheme(ABC):
    """The interface every version scheme provides to :class:`versio.version.Version`.

    A scheme parses a version string into parts, formats parts back into a string,
    computes the comparison key of parts, and bumps parts. Parts are never changed in
    place: bump returns new parts.
    """

    def __init__(self, name: str, description: str | None = None) -> None:
        """
        Args:
            name: the name of the versioning scheme.
            description: the description of the versioning scheme, defaults to the name.
        """
        self.name = name
        self.description = description or name
        #: the lower case field names, one per part
        self.fields: tuple[str, ...] = ()
        #: lower case subfield name -> (field name, index within the field)
        self.subfields: dict[str, tuple[str, int]] = {}

    def __repr__(self) -> str:
        return f"<{type(self).__name__} {self.name!r}>"

    @abstractmethod
    def parse(self, version_str: str) -> list[str | None] | None:
        """Parse a version string into its parts, or None if this scheme can not parse it."""

    @abstractmethod
    def format(self, parts: Parts) -> str:
        """Render the parts as a version string."""

    @abstractmethod
    def key(self, parts: Parts) -> Key:
        """The comparison key of the parts.  Versions with equal keys are equal."""

    @abstractmethod
    def bump(
        self,
        parts: Parts,
        field_name: str | None = None,
        sub_index: int = -1,
        sequence: int = -1,
        promote: bool = False,
    ) -> list[str | None]:
        """Return the parts of the bumped version.

        Raises:
            BumpError: the version can not be bumped as requested.
        """

    def is_match(self, version_str: str) -> bool:
        """Can this scheme parse the version string?"""
        return self.parse(version_str) is not None

    def field_index(self, field_name: str, sub_index: int) -> tuple[int, str, int]:
        """Resolve a field or subfield name (case insensitive).

        Returns:
            the field's position, the field's name, and the sub index (a subfield's index
            within its field, else the given sub_index).

        Raises:
            BumpError: the name is not a field or subfield of this scheme.
        """
        name = field_name.lower()
        if name in self.subfields:
            name, sub_index = self.subfields[name]
        if name not in self.fields:
            msg = f'"{field_name}" is not a field of the {self.name} version scheme, fields: {", ".join(self.fields)}'
            raise BumpError(msg)
        return self.fields.index(name), name, sub_index
