# SPDX-FileCopyrightText: 2026 Roy Wright
#
# SPDX-License-Identifier: MIT

"""The Semantic Versioning 2.0.0 version scheme: https://semver.org/"""

from __future__ import annotations

import re

from versio._base import AVersionScheme, Key, Parts, bump_numbers, to_int
from versio.errors import BumpError

# from https://semver.org/#is-there-a-suggested-regular-expression-regex-to-check-a-semver-string
_SEMVER_RE = re.compile(
    r"""
    (?P<major>0|[1-9]\d*)\.(?P<minor>0|[1-9]\d*)\.(?P<patch>0|[1-9]\d*)
    (?:-(?P<prerelease>(?:0|[1-9]\d*|\d*[a-zA-Z-][0-9a-zA-Z-]*)(?:\.(?:0|[1-9]\d*|\d*[a-zA-Z-][0-9a-zA-Z-]*))*))?
    (?:\+(?P<build>[0-9a-zA-Z-]+(?:\.[0-9a-zA-Z-]+)*))?
    """,
    re.VERBOSE | re.ASCII,
)

_NUMBER_FIELDS = ("major", "minor", "patch")


def _identifier_key(identifier: str) -> tuple[int, int | str]:
    # numeric identifiers compare numerically and have lower precedence than alphanumeric ones
    return (0, int(identifier)) if identifier.isdigit() else (1, identifier)


def _bump_identifiers(field_name: str, identifiers: str | None) -> str:
    """Increment the last identifier if numeric, else append a "1" identifier."""
    if identifiers is None:
        msg = f"There is no {field_name} to bump"
        raise BumpError(msg)
    *head, last = identifiers.split(".")
    tail = [str(int(last) + 1)] if last.isdigit() else [last, "1"]
    return ".".join([*head, *tail])


class SemVerScheme(AVersionScheme):
    """Semantic Versioning 2.0.0: `MAJOR.MINOR.PATCH[-PRERELEASE][+BUILD]`.

    Precedence follows the specification: a pre-release sorts before its release,
    pre-release identifiers compare one by one (numbers numerically, below text), and
    build metadata is ignored, so 1.0.0+a == 1.0.0+b.

    Fields: major, minor, patch, prerelease, build.
    """

    def __init__(self, name: str = "semver", description: str | None = None) -> None:
        super().__init__(name=name, description=description or "Semantic Versioning 2.0.0 (https://semver.org/)")
        self.fields = (*_NUMBER_FIELDS, "prerelease", "build")

    def parse(self, version_str: str) -> list[str | None] | None:
        match = _SEMVER_RE.fullmatch(version_str)
        return None if match is None else list(match.groups())

    def format(self, parts: Parts) -> str:
        major, minor, patch, prerelease, build = parts
        text = f"{major}.{minor}.{patch}"
        if prerelease is not None:
            text += f"-{prerelease}"
        if build is not None:
            text += f"+{build}"
        return text

    def key(self, parts: Parts) -> Key:
        prerelease = parts[3]
        numbers = tuple(to_int(part) for part in parts[:3])
        if prerelease is None:
            return (*numbers, (1,))
        return (*numbers, (0, tuple(_identifier_key(identifier) for identifier in prerelease.split("."))))

    def bump(
        self,
        parts: Parts,
        field_name: str | None = None,
        sub_index: int = -1,  # noqa: ARG002 (no field has sub parts)
        sequence: int = -1,
        promote: bool = False,  # noqa: ARG002 (no field has a sequence)
    ) -> list[str | None]:
        """Bump a field.

        Bumping major, minor or patch zeroes the numbers to its right and removes the
        prerelease and build.  Bumping prerelease or build increments its last identifier
        when numeric, else appends ".1" (rc -> rc.1 -> rc.2), and removes the build when
        bumping the prerelease.

        Args:
            parts: the version's parts.
            field_name: the field to bump.  Defaults to the number at position
                ``sequence`` (0 major, 1 minor, 2 patch) when that is given, else
                prerelease when present, else patch.
            sub_index: unused, no field has sub parts.
            sequence: when no field_name is given, the zero based number to bump.
            promote: unused, no field has a sequence.
        """
        if field_name is None:
            field_name = self._default_field(parts, sequence)
        index, name, _ = self.field_index(field_name, -1)
        if name in _NUMBER_FIELDS:
            numbers = bump_numbers([to_int(part) for part in parts[:3]], index)
            return [*map(str, numbers), None, None]
        # prerelease (which removes the build) or build
        return [*parts[:index], _bump_identifiers(name, parts[index]), *[None] * (len(self.fields) - index - 1)]

    @staticmethod
    def _default_field(parts: Parts, sequence: int) -> str:
        if sequence < 0:
            return "patch" if parts[3] is None else "prerelease"
        if sequence >= len(_NUMBER_FIELDS):
            msg = f"SemVer has {len(_NUMBER_FIELDS)} numbers, sequence {sequence} is out of range"
            raise BumpError(msg)
        return _NUMBER_FIELDS[sequence]
