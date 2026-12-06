# SPDX-FileCopyrightText: 2013 Roy Wright
# SPDX-FileCopyrightText: 2026 Roy Wright
#
# SPDX-License-Identifier: MIT

"""The PyPA version specifier (originally PEP 440) version scheme.

https://packaging.python.org/en/latest/specifications/version-specifiers/
"""

from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass, replace
from textwrap import dedent
from typing import Any

from versio._base import AVersionScheme, Key, Parts, bump_numbers, strip_trailing
from versio.errors import BumpError, EndOfSequenceError

# The specification's permissive pattern: it accepts every spelling that normalizes to a
# valid version, ex: "v1.0", "1.0-RC1", "1.0.post", "1.0-1", "1.0+ubuntu-1".
_PEP440_RE = re.compile(
    r"""
    v?
    (?:(?P<epoch>[0-9]+)!)?
    (?P<release>[0-9]+(?:\.[0-9]+)*)
    (?:[-_.]?(?P<pre_l>alpha|a|beta|b|preview|pre|c|rc)[-_.]?(?P<pre_n>[0-9]+)?)?
    (?:-(?P<post_n1>[0-9]+)|[-_.]?(?P<post_l>post|rev|r)[-_.]?(?P<post_n2>[0-9]+)?)?
    (?:[-_.]?(?P<dev_l>dev)[-_.]?(?P<dev_n>[0-9]+)?)?
    (?:\+(?P<local>[a-z0-9]+(?:[-_.][a-z0-9]+)*))?
    """,
    re.VERBOSE | re.IGNORECASE | re.ASCII,
)

_PRE_LABELS = {"a": "a", "alpha": "a", "b": "b", "beta": "b", "c": "rc", "pre": "rc", "preview": "rc", "rc": "rc"}

#: the pre-release labels in bump order
PRE_SEQUENCE = ("a", "b", "rc")

# the fields that are cleared (set to None) when a field to their left is bumped, in order
_CLEARABLE = ("pre", "post", "dev", "local")

# comparison key sentinels: _NEG sorts before and _POS after any present (1, value)
_NEG: Key = (0,)
_POS: Key = (2,)

_DESCRIPTION = dedent("""\
    PyPA version specifiers (PEP 440)

    [N!]N(.N)*[{a|b|rc}N][.postN][.devN][+local]

    Epoch segment: N!
    Release segment: N(.N)*
    Pre-release segment: {a|b|rc}N
    Post-release segment: .postN
    Development release segment: .devN
    Local version label: +local

    Alternative spellings (case, separators, alpha/beta/c/pre/preview, rev/r, implicit
    numbers, a leading "v", surrounding whitespace) are accepted and normalized.
    """)


@dataclass(frozen=True)
class _Pep440:
    """A parsed PEP 440 version."""

    epoch: int = 0
    release: tuple[int, ...] = (0,)
    pre: tuple[str, int] | None = None
    post: int | None = None
    dev: int | None = None
    local: tuple[str, ...] | None = None

    @classmethod
    def from_match(cls, match: re.Match[str]) -> _Pep440:
        return cls(
            epoch=_number(match["epoch"]),
            release=tuple(map(int, match["release"].split("."))),
            pre=_parse_pre(match),
            post=_parse_post(match),
            dev=_parse_dev(match),
            local=_parse_local(match),
        )

    @classmethod
    def from_parts(cls, parts: Parts) -> _Pep440:
        match = _PEP440_RE.fullmatch("".join(part or "" for part in parts))
        if match is None:
            msg = f"Invalid PEP 440 parts: {parts!r}"
            raise ValueError(msg)
        return cls.from_match(match)

    def to_parts(self) -> list[str | None]:
        return [
            _render(self.epoch or None, "{}!"),
            ".".join(map(str, self.release)),
            _render(self.pre, "{0[0]}{0[1]}"),
            _render(self.post, ".post{}"),
            _render(self.dev, ".dev{}"),
            _render(self.local, "+{}", ".".join),
        ]

    def cleared(self, field_name: str, inclusive: bool) -> _Pep440:
        """Clear the fields to the right of field_name, and field_name itself if inclusive."""
        position = _CLEARABLE.index(field_name) if field_name in _CLEARABLE else -1
        kept = max(position + 1 - inclusive, 0)
        return _Pep440(
            self.epoch,
            self.release,
            self.pre if kept > 0 else None,
            self.post if kept > 1 else None,
            self.dev if kept > 2 else None,
        )


def _number(text: str | None) -> int:
    """An omitted number is 0, ex: 1.0.post == 1.0.post0."""
    return int(text or 0)


def _parse_pre(match: re.Match[str]) -> tuple[str, int] | None:
    label = match["pre_l"]
    if label is None:
        return None
    return _PRE_LABELS[label.lower()], _number(match["pre_n"])


def _parse_post(match: re.Match[str]) -> int | None:
    if match["post_n1"] is not None:  # the implicit form: 1.0-1
        return int(match["post_n1"])
    if match["post_l"] is None:
        return None
    return _number(match["post_n2"])


def _parse_dev(match: re.Match[str]) -> int | None:
    return None if match["dev_l"] is None else _number(match["dev_n"])


def _parse_local(match: re.Match[str]) -> tuple[str, ...] | None:
    """Lower case, "." separated, and leading zeros stripped from numeric segments."""
    local = match["local"]
    if local is None:
        return None
    return tuple(map(_normalize_segment, re.split(r"[-_.]", local.lower())))


def _normalize_segment(segment: str) -> str:
    return str(int(segment)) if segment.isdigit() else segment


def _render(value: Any, template: str, convert: Callable[[Any], Any] = lambda value: value) -> str | None:
    return None if value is None else template.format(convert(value))


def _optional_key(value: int | None, missing: Key) -> Key:
    return missing if value is None else (1, value)


def _pre_key(version: _Pep440) -> Key:
    # a development release of a final release sorts before its pre-releases: 1.0.dev1 < 1.0a1
    if version.pre is None and version.post is None and version.dev is not None:
        return _NEG
    return _POS if version.pre is None else (1, version.pre)


def _local_key(local: tuple[str, ...] | None) -> Key:
    # numeric segments sort after alphanumeric ones and compare as integers
    if local is None:
        return _NEG
    return (1, tuple((1, int(segment)) if segment.isdigit() else (0, segment) for segment in local))


def _check_sub_index(field_name: str, sub_index: int) -> None:
    if sub_index not in (-1, 0, 1):
        msg = f"The {field_name} field has two sub parts (label, number), sub_index {sub_index} is out of range"
        raise BumpError(msg)


def _next_number(field_name: str, value: int | None, sub_index: int) -> int:
    """Bump a post or dev number.  Its label is the only one in its sequence."""
    _check_sub_index(field_name, sub_index)
    if value is None:
        return 1
    if sub_index == 0:
        msg = f'Can not bump the "{field_name}" label past the end of its sequence'
        raise EndOfSequenceError(msg)
    return value + 1


def _bump_epoch(version: _Pep440, _sub_index: int) -> _Pep440:
    return replace(version, epoch=version.epoch + 1)


def _bump_release(version: _Pep440, sub_index: int) -> _Pep440:
    return replace(version, release=tuple(bump_numbers(version.release, sub_index))).cleared("release", False)


def _bump_pre(version: _Pep440, sub_index: int) -> _Pep440:
    _check_sub_index("pre", sub_index)
    if version.pre is None:
        pre = (PRE_SEQUENCE[0], 1)
    elif sub_index == 0:
        pre = (_next_pre_label(version.pre[0]), 1)
    else:
        pre = (version.pre[0], version.pre[1] + 1)
    return replace(version, pre=pre).cleared("pre", False)


def _next_pre_label(label: str) -> str:
    index = PRE_SEQUENCE.index(label) + 1
    if index >= len(PRE_SEQUENCE):
        msg = f'Can not bump the pre-release label "{label}" past the end of its sequence {PRE_SEQUENCE}'
        raise EndOfSequenceError(msg)
    return PRE_SEQUENCE[index]


def _bump_post(version: _Pep440, sub_index: int) -> _Pep440:
    return replace(version, post=_next_number("post", version.post, sub_index)).cleared("post", False)


def _bump_dev(version: _Pep440, sub_index: int) -> _Pep440:
    return replace(version, dev=_next_number("dev", version.dev, sub_index)).cleared("dev", False)


def _bump_local(version: _Pep440, sub_index: int) -> _Pep440:
    """Increment the last segment if numeric, else append a "1" segment."""
    _check_sub_index("local", sub_index)
    if version.local is None:
        return replace(version, local=("1",))
    if sub_index == 0:
        msg = 'Can not bump the "local" label "+" past the end of its sequence'
        raise EndOfSequenceError(msg)
    *head, last = version.local
    tail = [str(int(last) + 1)] if last.isdigit() else [last, "1"]
    return replace(version, local=(*head, *tail))


_BUMPERS: dict[str, Callable[[_Pep440, int], _Pep440]] = {
    "epoch": _bump_epoch,
    "release": _bump_release,
    "pre": _bump_pre,
    "post": _bump_post,
    "dev": _bump_dev,
    "local": _bump_local,
}


class Pep440Scheme(AVersionScheme):
    """The PyPA version specifiers scheme (originally PEP 440).

    Parsing accepts the alternative spellings the specification allows and normalizes
    them, so ``str(Version("1.0-RC1"))`` is ``"1.0rc1"``.  Ordering follows the
    specification, ex: ``1.0.dev1 < 1.0a1 < 1.0rc1 < 1.0 < 1.0+local < 1.0.post1``.

    Fields: epoch, release, pre, post, dev, local.  The release subfields are major (0),
    minor (1), micro/tiny/patch (2) and tiny2 (3).
    """

    def __init__(self, name: str = "pep440", description: str | None = None) -> None:
        super().__init__(name=name, description=description or _DESCRIPTION)
        self.fields = ("epoch", "release", "pre", "post", "dev", "local")
        self.subfields = {
            "major": ("release", 0),
            "minor": ("release", 1),
            "micro": ("release", 2),
            "tiny": ("release", 2),
            "patch": ("release", 2),
            "tiny2": ("release", 3),
        }
        self.sequences = {"pre": list(PRE_SEQUENCE), "post": [".post"], "dev": [".dev"], "local": ["+"]}

    def parse(self, version_str: str) -> list[str | None] | None:
        """Parse and normalize the version.

        Returns:
            the normalized parts: [epoch ("N!"), release, pre, post (".postN"), dev
            (".devN"), local ("+local")], or None if not a valid version.
        """
        match = _PEP440_RE.fullmatch(version_str.strip())
        return None if match is None else _Pep440.from_match(match).to_parts()

    def format(self, parts: Parts) -> str:
        return "".join(part for part in parts if part)

    def key(self, parts: Parts) -> Key:
        version = _Pep440.from_parts(parts)
        return (
            version.epoch,
            tuple(strip_trailing(version.release, 0)),
            _pre_key(version),
            _optional_key(version.post, _NEG),
            _optional_key(version.dev, _POS),
            _local_key(version.local),
        )

    def bump(
        self,
        parts: Parts,
        field_name: str | None = None,
        sub_index: int = -1,
        sequence: int = -1,
        promote: bool = False,
    ) -> list[str | None]:
        """Bump a field, clearing the fields to its right (except when bumping the epoch).

        Args:
            parts: the version's parts.
            field_name: the field or subfield to bump.  Defaults to the release number at
                position ``sequence`` when that is given, else the least significant of
                dev, post and pre that is present, else the last release number.
            sub_index: for release, the number to bump (an index past the end adds numbers);
                for pre, post, dev and local, 0 bumps the label and -1 or 1 the number.
            sequence: when no field_name is given, the zero based release number to bump.
            promote: when bumping a label past the end of its sequence, remove the field
                (ex: 1.0rc1 -> 1.0) instead of raising EndOfSequenceError.
        """
        version = _Pep440.from_parts(parts)
        if field_name is None:
            field_name, sub_index = _default_field(version, sub_index, sequence)
        _, name, sub_index = self.field_index(field_name, sub_index)
        try:
            return _BUMPERS[name](version, sub_index).to_parts()
        except EndOfSequenceError:
            if not promote:
                raise
            return version.cleared(name, True).to_parts()


def _default_field(version: _Pep440, sub_index: int, sequence: int) -> tuple[str, int]:
    if sequence >= 0:
        return "release", sequence
    for name in ("dev", "post", "pre"):
        if getattr(version, name) is not None:
            return name, sub_index
    return "release", -1
