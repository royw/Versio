# SPDX-FileCopyrightText: 2013 Roy Wright
# SPDX-FileCopyrightText: 2026 Roy Wright
#
# SPDX-License-Identifier: MIT

"""Versio: a generic version class that supports multiple version schemes, comparison and bumping."""

from __future__ import annotations

# NOTE: Project standard violation - no code in __init__.py files
# A library re-exports its public API from the package, so users can: from versio import Version
from importlib import metadata

from versio.errors import BumpError, EndOfSequenceError, InvalidVersionError
from versio.version import Version
from versio.version_scheme import (
    AVersionScheme,
    Pep440Scheme,
    Pep440VersionScheme,
    PerlVersionScheme,
    SemVerScheme,
    SemVerVersionScheme,
    Simple3VersionScheme,
    Simple4VersionScheme,
    Simple5VersionScheme,
    VariableDottedIntegerVersionScheme,
    VersionScheme,
    VersionSplitScheme,
)

try:
    __version__ = metadata.version("Versio")
except metadata.PackageNotFoundError:  # running from a source tree that is not installed
    __version__ = "0.0.0"

__all__ = [
    "AVersionScheme",
    "BumpError",
    "EndOfSequenceError",
    "InvalidVersionError",
    "Pep440Scheme",
    "Pep440VersionScheme",
    "PerlVersionScheme",
    "SemVerScheme",
    "SemVerVersionScheme",
    "Simple3VersionScheme",
    "Simple4VersionScheme",
    "Simple5VersionScheme",
    "VariableDottedIntegerVersionScheme",
    "Version",
    "VersionScheme",
    "VersionSplitScheme",
    "__version__",
]
