# SPDX-FileCopyrightText: 2013 Roy Wright
# SPDX-FileCopyrightText: 2026 Roy Wright
#
# SPDX-License-Identifier: MIT

"""An immutable version class that supports comparison and version bumping.

Bumping increments a version by part, for example bumping the minor part of '1.2.3'
yields a new version, '1.3.0'.

If you don't specify which version scheme a version uses, then it uses the first scheme
from the ``Version.supported_version_schemes`` list that successfully parses the version
string.  By default, that list holds just Pep440VersionScheme.  To change the list, use
``Version.set_supported_version_schemes(schemes)``.  For example::

    from versio.version_scheme import Simple3VersionScheme, PerlVersionScheme

    Version.set_supported_version_schemes([Simple3VersionScheme, PerlVersionScheme])
"""

from __future__ import annotations

from collections.abc import Callable, Iterable
from typing import Any, ClassVar

from versio._base import AVersionScheme, Key, Parts
from versio.errors import InvalidVersionError
from versio.version_scheme import Pep440VersionScheme

__all__ = ["Version"]


def _require_str(version_str: object) -> None:
    if not isinstance(version_str, str):
        msg = f"A version must be a string, not {type(version_str).__name__}"
        raise TypeError(msg)


class Version:
    """An immutable version bound to a version scheme.

    Versions are hashable, and compare with versions of the same scheme or with strings,
    which are parsed with the version's scheme.  Comparing versions of different schemes
    is not supported: ``==`` is False and ``<`` raises TypeError.
    """

    __slots__ = ("_key", "_parts", "_scheme")

    #: The schemes tried, in order, when parsing a string without a given scheme.
    supported_version_schemes: ClassVar[list[AVersionScheme]] = [Pep440VersionScheme]

    _key: Key
    _parts: tuple[str | None, ...]
    _scheme: AVersionScheme

    def __init__(self, version_str: str, scheme: AVersionScheme | None = None) -> None:
        """Parse a version string.

        Args:
            version_str: the version.
            scheme: the version scheme to parse with, or None to try the
                supported_version_schemes in order.

        Raises:
            InvalidVersionError: the scheme(s) can not parse the version string.
            TypeError: the version is not a string.
        """
        _require_str(version_str)
        self._set(*self._parse(version_str, scheme))

    @classmethod
    def from_parts(cls, scheme: AVersionScheme, parts: Parts) -> Version:
        """Create a version from parts already parsed by the scheme."""
        version = cls.__new__(cls)
        version._set(scheme, parts)
        return version

    @classmethod
    def set_supported_version_schemes(cls, schemes: Iterable[AVersionScheme]) -> None:
        """Set the list of version schemes used when parsing a string without a scheme."""
        cls.supported_version_schemes = list(schemes)

    @classmethod
    def _parse(cls, version_str: str, scheme: AVersionScheme | None) -> tuple[AVersionScheme, Parts]:
        schemes = cls.supported_version_schemes if scheme is None else [scheme]
        for trial_scheme in schemes:
            parts = trial_scheme.parse(version_str)
            if parts is not None:
                return trial_scheme, parts
        names = ", ".join(trial_scheme.name for trial_scheme in schemes)
        msg = f'Can not parse "{version_str}" with the version scheme(s): {names}'
        raise InvalidVersionError(msg)

    def _set(self, scheme: AVersionScheme, parts: Parts) -> None:
        object.__setattr__(self, "_scheme", scheme)
        object.__setattr__(self, "_parts", tuple(parts))
        object.__setattr__(self, "_key", scheme.key(parts))

    def __setattr__(self, name: str, value: object) -> None:
        msg = f"Version is immutable, can not set {name}"
        raise AttributeError(msg)

    def __delattr__(self, name: str) -> None:
        msg = f"Version is immutable, can not delete {name}"
        raise AttributeError(msg)

    def __reduce__(self) -> tuple[Callable[..., Version], tuple[AVersionScheme, tuple[str | None, ...]]]:
        return type(self).from_parts, (self._scheme, self._parts)

    @property
    def scheme(self) -> AVersionScheme:
        """The version scheme."""
        return self._scheme

    @property
    def parts(self) -> tuple[str | None, ...]:
        """The version's parts, one per field of the scheme (None for an absent part)."""
        return self._parts

    def __str__(self) -> str:
        return self._scheme.format(self._parts)

    def __repr__(self) -> str:
        return f"Version({str(self)!r}, scheme={self._scheme!r})"

    def __hash__(self) -> int:
        return hash((self._scheme.name, self._key))

    def bump(
        self,
        field_name: str | None = None,
        sub_index: int = -1,
        sequence: int = -1,
        promote: bool = False,
    ) -> Version:
        """Return a new version with the given field incremented by one.

        Fields to the right of the bumped field are cleared.  See the scheme's bump method
        for the fields and defaults of each scheme.

        Args:
            field_name: the field (or subfield) name, case insensitive.  None bumps the
                scheme's default field, or the part at position ``sequence``.
            sub_index: the index within the field.
            sequence: when no field_name is given, the zero based part to bump.
            promote: when bumping a label past the end of its sequence, remove the field
                instead of raising an error.

        Raises:
            BumpError: the version can not be bumped as requested.
        """
        parts = self._scheme.bump(self._parts, field_name, sub_index=sub_index, sequence=sequence, promote=promote)
        return type(self).from_parts(self._scheme, parts)

    # comparisons

    def _other_key(self, other: object) -> Key | None:
        """The key of a comparable version or string, else None."""
        if isinstance(other, str):
            try:
                other = Version(other, scheme=self._scheme)
            except InvalidVersionError:
                return None
        if isinstance(other, Version) and self._same_scheme(other._scheme):
            return other._key
        return None

    def _same_scheme(self, scheme: AVersionScheme) -> bool:
        # by type and name, not identity, so unpickled versions compare with the originals
        return type(scheme) is type(self._scheme) and scheme.name == self._scheme.name

    def _compare(self, other: object, method: Callable[[Key, Key], bool]) -> Any:
        key = self._other_key(other)
        return NotImplemented if key is None else method(self._key, key)

    def __eq__(self, other: object) -> Any:
        return self._compare(other, lambda mine, theirs: mine == theirs)

    def __ne__(self, other: object) -> Any:
        return self._compare(other, lambda mine, theirs: mine != theirs)

    def __lt__(self, other: object) -> Any:
        return self._compare(other, lambda mine, theirs: mine < theirs)

    def __le__(self, other: object) -> Any:
        return self._compare(other, lambda mine, theirs: mine <= theirs)

    def __gt__(self, other: object) -> Any:
        return self._compare(other, lambda mine, theirs: mine > theirs)

    def __ge__(self, other: object) -> Any:
        return self._compare(other, lambda mine, theirs: mine >= theirs)
