# SPDX-FileCopyrightText: 2013 Roy Wright
# SPDX-FileCopyrightText: 2026 Roy Wright
#
# SPDX-License-Identifier: MIT

"""Version schemes: how a version string is parsed, formatted, compared and bumped.

The included schemes:

* **Pep440VersionScheme**: PyPA version specifiers (PEP 440), ex: 1!2.0.1rc1.post2.dev3+local
* **SemVerVersionScheme**: Semantic Versioning 2.0.0, ex: 1.2.3-rc.1+build.5
* **Simple3VersionScheme**: A.B.C where A, B, and C are integers
* **Simple4VersionScheme**: A.B.C.D where A, B, C, and D are integers
* **Simple5VersionScheme**: A.B.C.D[.E] where A-E are integers (a missing E is filled in as 0)
* **PerlVersionScheme**: A.BB where the minor part is formatted with at least two digits, ex: 1.02
* **VariableDottedIntegerVersionScheme**: any number of dot separated integers, ex: 1.2.3.4.5

Define your own regular expression based scheme by creating a :class:`VersionScheme`, a
variable length one with :class:`VersionSplitScheme`, or anything else by subclassing
:class:`AVersionScheme`.
"""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from typing import Any

from versio._base import (
    AVersionScheme,
    Key,
    Parts,
    bump_numbers,
    bump_sequence,
    natural_key,
    strip_trailing,
)
from versio._pep440 import Pep440Scheme
from versio._semver import SemVerScheme
from versio.errors import BumpError, EndOfSequenceError

__all__ = [
    "AVersionScheme",
    "Pep440Scheme",
    "Pep440VersionScheme",
    "PerlVersionScheme",
    "SemVerScheme",
    "SemVerVersionScheme",
    "Simple3VersionScheme",
    "Simple4VersionScheme",
    "Simple5VersionScheme",
    "VariableDottedIntegerVersionScheme",
    "VersionScheme",
    "VersionSplitScheme",
]

_DOTTED_INT_RE = re.compile(r"\d+(?:\.\d+)*", re.ASCII)
_LABEL_NUMBER_RE = re.compile(r"(\D*?)(\d+)", re.ASCII)


class VersionScheme(AVersionScheme):
    """A version scheme defined by a regular expression with one group per field.

    You need to keep the regular expression, the format string, the optional field types,
    and the fields list consistent.  For a scheme with N parts the regular expression
    must have N groups, the format string takes N arguments to str.format(), and there
    must be N unique field names.
    """

    def __init__(
        self,
        name: str,
        parse_regex: str,
        clear_value: str | None,
        format_str: str,
        format_types: Sequence[type[Any] | None] | None = None,
        fields: Sequence[str] | None = None,
        subfields: Mapping[str, Sequence[str]] | None = None,
        parse_flags: int | re.RegexFlag = 0,
        compare_order: Sequence[int] | None = None,
        compare_fill: Sequence[str] | None = None,
        sequences: Mapping[str, Sequence[str]] | None = None,
        description: str | None = None,
    ) -> None:
        """
        Args:
            name: the name of the versioning scheme.
            parse_regex: the regular expression that parses (all of) a version string.
            clear_value: the value that groups which did not participate in the match, and
                the fields to the right of a bumped field, are set to.
            format_str: the str.format() string that reassembles the parts into a version.
            format_types: the types the parts are cast to before formatting, default str.
            fields: the field names, one per regular expression group.
            subfields: field name -> names of the dot separated numbers within the field.
            parse_flags: the regular expression flags, ex: re.VERBOSE.
            compare_order: the order in which the parts are compared, default left to right.
            compare_fill: per part, the value compared in place of an absent part, default
                "~" (which sorts after letters and numbers).  "" sorts before everything.
            sequences: field name -> the allowed labels of the field, in bump order.
            description: the description of the versioning scheme.
        """
        super().__init__(name=name, description=description)
        self.parse_regex = parse_regex
        self.parse_flags = parse_flags
        self._regex = re.compile(parse_regex, parse_flags)
        self.clear_value = clear_value
        self.format_str = format_str
        self.format_types: tuple[type[Any] | None, ...] = tuple(format_types or ())
        self.fields = tuple(map(str.lower, fields or ()))
        self.subfields = _subfield_map(subfields)
        self.compare_order = _optional_tuple(compare_order)
        self.compare_fill = _optional_tuple(compare_fill)
        self.sequences = _sequence_map(sequences)

    def parse(self, version_str: str) -> list[str | None] | None:
        match = self._regex.fullmatch(version_str)
        if match is None:
            return None
        return [self.clear_value if group is None else group for group in match.groups()]

    def format(self, parts: Parts) -> str:
        casts = list(self.format_types) + [str] * (len(parts) - len(self.format_types))
        return self.format_str.format(*(_cast(part, cast) for part, cast in zip(parts, casts, strict=False)))

    def key(self, parts: Parts) -> Key:
        order = self.compare_order or range(len(parts))
        return tuple(natural_key(self._compared_value(parts, index)) for index in order)

    def _compared_value(self, parts: Parts, index: int) -> str:
        part = parts[index] if index < len(parts) else None
        if part is not None:
            return part
        return self.compare_fill[index] if self.compare_fill else "~"

    def bump(
        self,
        parts: Parts,
        field_name: str | None = None,
        sub_index: int = -1,
        sequence: int = -1,
        promote: bool = False,
    ) -> list[str | None]:
        """Bump a field, setting the fields to its right to clear_value.

        Args:
            parts: the version's parts.
            field_name: the field or subfield to bump.  Defaults to the part at position
                ``sequence`` when that is given, else the last field.
            sub_index: for a dotted number field, the number to bump (an index past the end
                adds numbers); for a label+number field (ex: rc2), 0 bumps the label and -1
                or 1 the number.
            sequence: when no field_name is given, the zero based part to bump.
            promote: when bumping a label past the end of its sequence, set the field to
                clear_value instead of raising EndOfSequenceError.
        """
        if field_name is None and sequence >= 0:
            return bump_sequence(parts, sequence, self.clear_value)
        if field_name is None:
            field_name = self._last_field()
        index, name, sub_index = self.field_index(field_name, sub_index)
        if index >= len(parts):
            msg = f'The {self.name} version scheme has no part for the "{name}" field'
            raise BumpError(msg)
        result = list(parts)
        result[index] = self._bump_field(name, parts[index], sub_index, promote)
        result[index + 1 :] = [self.clear_value] * (len(result) - index - 1)
        return result

    def _last_field(self) -> str:
        if not self.fields:
            msg = f"The {self.name} version scheme has no fields to bump"
            raise BumpError(msg)
        return self.fields[-1]

    def _bump_field(self, name: str, part: str | None, sub_index: int, promote: bool) -> str | None:
        try:
            return self._increment(name, part, sub_index)
        except EndOfSequenceError:
            if not promote:
                raise
            return self.clear_value

    def _increment(self, name: str, part: str | None, sub_index: int) -> str:
        if part is None:
            return f"{self.sequences.get(name, [''])[0]}1"
        if _DOTTED_INT_RE.fullmatch(part):
            return _bump_dotted(part, sub_index)
        match = _LABEL_NUMBER_RE.fullmatch(part)
        if match is None:
            msg = f'Can not bump the {name} value "{part}"'
            raise BumpError(msg)
        return self._increment_label_number(name, match.group(1), int(match.group(2)), sub_index)

    def _increment_label_number(self, name: str, label: str, number: int, sub_index: int) -> str:
        if sub_index in (-1, 1):
            return f"{label}{number + 1}"
        if sub_index != 0:
            msg = f"The {name} field has two sub parts (label, number), sub_index {sub_index} is out of range"
            raise BumpError(msg)
        return f"{self._next_label(name, label)}1"

    def _next_label(self, name: str, label: str) -> str:
        labels = self.sequences.get(name, [])
        if label not in labels:
            msg = f'Can not bump the {name} label "{label}", it is not in the sequence {labels}'
            raise BumpError(msg)
        index = labels.index(label) + 1
        if index >= len(labels):
            msg = f'Can not bump the {name} label "{label}" past the end of its sequence {labels}'
            raise EndOfSequenceError(msg)
        return labels[index]


def _subfield_map(subfields: Mapping[str, Sequence[str]] | None) -> dict[str, tuple[str, int]]:
    """subfield name -> (field name, index in the field), all lower case."""
    return {
        subfield.lower(): (field.lower(), index)
        for field, names in (subfields or {}).items()
        for index, subfield in enumerate(names or ())
    }


def _sequence_map(sequences: Mapping[str, Sequence[str]] | None) -> dict[str, list[str]]:
    """lower case field name -> the field's labels in bump order."""
    return {field.lower(): list(labels) for field, labels in (sequences or {}).items()}


def _optional_tuple(values: Sequence[Any] | None) -> tuple[Any, ...] | None:
    return tuple(values) if values else None


def _bump_dotted(part: str, sub_index: int) -> str:
    numbers = bump_numbers([int(number) for number in part.split(".")], sub_index)
    return ".".join(map(str, numbers))


def _cast(part: str | None, cast: type[Any] | None) -> Any:
    """Cast a part for formatting.  An absent part is "", a part the cast rejects is unchanged."""
    if part is None:
        return ""
    try:
        return (cast or str)(part)
    except ValueError:
        return part


class VersionSplitScheme(AVersionScheme):
    """A variable number of segments, ex: "1.2.3" => ['1', '2', '3'].

    Versions compare segment by segment, numbers numerically, where missing segments
    count as zero, so "1.2" == "1.2.0".
    """

    def __init__(
        self,
        name: str,
        split_regex: str = r"\.",
        clear_value: str = "0",
        join_str: str = ".",
        description: str | None = None,
        part_regex: str = r"\d+",
    ) -> None:
        """
        Args:
            name: the name of the versioning scheme.
            split_regex: the regular expression that splits the version into segments.
            clear_value: the value of segments to the right of a bumped segment.
            join_str: the string that joins the segments.
            description: the description of the versioning scheme.
            part_regex: the regular expression every segment must match.
        """
        super().__init__(name=name, description=description)
        self.split_regex = split_regex
        self.clear_value = clear_value
        self.join_str = join_str
        self.part_regex = part_regex
        self._part_re = re.compile(part_regex, re.ASCII)

    def parse(self, version_str: str) -> list[str | None] | None:
        parts = re.split(self.split_regex, version_str)
        if all(self._part_re.fullmatch(part) for part in parts):
            return list(parts)
        return None

    def format(self, parts: Parts) -> str:
        return self.join_str.join(self.clear_value if part is None else part for part in parts)

    def key(self, parts: Parts) -> Key:
        return tuple(strip_trailing([natural_key(part or self.clear_value) for part in parts], ()))

    def bump(
        self,
        parts: Parts,
        field_name: str | None = None,
        sub_index: int = -1,  # noqa: ARG002 (segments have no sub parts)
        sequence: int = -1,
        promote: bool = False,  # noqa: ARG002 (segments have no sequences)
    ) -> list[str | None]:
        """Bump the segment at position ``sequence``, default the last segment.

        Segments past the end are added, and the segments to the right are cleared.
        """
        if field_name is not None:
            msg = f'The {self.name} version scheme has no named fields, use "sequence" to select a segment'
            raise BumpError(msg)
        return bump_sequence(parts, sequence if sequence >= 0 else len(parts) - 1, self.clear_value)


# now define the supported version schemes:

Simple3VersionScheme = VersionScheme(
    name="A.B.C",
    parse_regex=r"(\d+)\.(\d+)\.(\d+)",
    clear_value="0",
    format_str="{0}.{1}.{2}",
    fields=["Major", "Minor", "Tiny"],
    description="Simple Major.Minor.Tiny version scheme",
)

Simple4VersionScheme = VersionScheme(
    name="A.B.C.D",
    parse_regex=r"(\d+)\.(\d+)\.(\d+)\.(\d+)",
    clear_value="0",
    format_str="{0}.{1}.{2}.{3}",
    fields=["Major", "Minor", "Tiny", "Tiny2"],
    description="Simple Major.Minor.Tiny.Tiny2 version scheme",
)

Simple5VersionScheme = VersionScheme(
    name="A.B.C.D.E",
    parse_regex=r"(\d+)\.(\d+)\.(\d+)\.(\d+)(?:\.(\d+))?",
    clear_value="0",
    format_str="{0}.{1}.{2}.{3}.{4}",
    format_types=[int, int, int, int, int],
    fields=["Major", "Minor", "Tiny", "Build", "Patch"],
    description="Simple Major.Minor.Tiny.Build.Patch version scheme (a missing Patch is 0)",
)

VariableDottedIntegerVersionScheme = VersionSplitScheme(
    name="A.B...",
    description="A variable number of dot separated integers version scheme",
)

Pep440VersionScheme = Pep440Scheme()

SemVerVersionScheme = SemVerScheme()

PerlVersionScheme = VersionScheme(
    name="A.B",
    parse_regex=r"(\d+)\.(\d+)",
    clear_value="0",
    format_str="{0:d}.{1:02d}",
    format_types=[int, int],
    fields=["Major", "Minor"],
    description="perl Major.Minor version scheme",
)
