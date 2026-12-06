# SPDX-FileCopyrightText: 2013 Roy Wright
# SPDX-FileCopyrightText: 2026 Roy Wright
#
# SPDX-License-Identifier: MIT

"""A mixin that makes objects comparable and hashable by a key.

http://regebro.wordpress.com/2010/12/13/python-implementing-rich-comparison-the-correct-way/

Versio's own Version class no longer uses this mixin.  It is kept for compatibility.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any


class ComparableMixin:
    """Mix in this class and implement a **_cmpkey()** method to make an object comparable.

    The key must not change while the object is in a set or used as a dict key.
    """

    def _cmpkey(self) -> Any:
        """The comparison key, implemented by the child class."""
        raise NotImplementedError

    def _compare(self, other: object, method: Callable[[Any, Any], bool]) -> Any:
        """Compare the keys with the method, or NotImplemented if other has no comparable key."""
        try:
            return method(self._cmpkey(), other._cmpkey())  # type: ignore[attr-defined]
        except (AttributeError, TypeError):
            return NotImplemented

    def __hash__(self) -> int:
        return hash(self._cmpkey())

    def __lt__(self, other: object) -> Any:
        return self._compare(other, lambda mine, theirs: mine < theirs)

    def __le__(self, other: object) -> Any:
        return self._compare(other, lambda mine, theirs: mine <= theirs)

    def __eq__(self, other: object) -> Any:
        return self._compare(other, lambda mine, theirs: mine == theirs)

    def __ge__(self, other: object) -> Any:
        return self._compare(other, lambda mine, theirs: mine >= theirs)

    def __gt__(self, other: object) -> Any:
        return self._compare(other, lambda mine, theirs: mine > theirs)

    def __ne__(self, other: object) -> Any:
        return self._compare(other, lambda mine, theirs: mine != theirs)
