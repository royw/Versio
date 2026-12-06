# SPDX-FileCopyrightText: 2013 Roy Wright
# SPDX-FileCopyrightText: 2026 Roy Wright
#
# SPDX-License-Identifier: MIT

"""Exceptions raised by Versio."""

from __future__ import annotations


class InvalidVersionError(ValueError, AttributeError):
    """A version string could not be parsed by the version scheme(s).

    Subclasses :class:`AttributeError` as well as :class:`ValueError` so code written for
    Versio < 1.0, which raised :class:`AttributeError`, keeps working.
    """


class BumpError(ValueError):
    """A version could not be bumped as requested.

    For example: an unknown field name, or bumping past the end of a field's sequence
    without ``promote=True``.
    """


class EndOfSequenceError(BumpError):
    """Bumping a field's label would go past the end of the field's sequence."""
