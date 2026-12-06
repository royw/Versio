<!--
SPDX-FileCopyrightText: 2013 Roy Wright
SPDX-FileCopyrightText: 2026 Roy Wright

SPDX-License-Identifier: MIT
-->

# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to
[Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [1.0.0] - 2026-12-05

See "Upgrading from Versio 0.x" in the README for the breaking changes.

### Added

- `SemVerVersionScheme`: Semantic Versioning 2.0.0.
- PEP 440 epochs (`1!2.0`) and the `epoch` field, and the `micro` and `patch`
  aliases of the `tiny` release subfield.
- PEP 440 normalization of every spelling the specification allows, ex:
  `v1.0-RC1` is `1.0rc1` and `1.0-1` is `1.0.post1`.
- Versions are hashable, picklable and copyable.
- `InvalidVersionError`, `BumpError` and `EndOfSequenceError` exceptions.
- `AVersionScheme.is_match()`, `Version.from_parts()`, and type hints
  (`py.typed`).
- The README recommends `packaging.version` when PEP 440 is all you need.

### Changed

- Versions are immutable: `bump()` returns a new version instead of changing
  the version and returning a bool.
- A bump that is not possible raises `BumpError` instead of returning False.
- A version that can not be parsed raises `InvalidVersionError` (an
  `AttributeError` and a `ValueError`) instead of a `TypeError` about unpacking
  None. A version that is not a string raises `TypeError`.
- The PEP 440 pre-release sequence is `a`, `b`, `rc` (`c` is normalized to
  `rc`), and `Version.parts` is a tuple that starts with the epoch.
- The default PEP 440 bump field is the least significant of dev, post and pre
  that is present, else the last release number (it was local, so `1.2.3`
  became `1.2.3+1`).
- Versions compare only with versions of the same scheme, or with strings.
- `VersionSplitScheme` validates each segment (`part_regex`, default digits),
  so `VariableDottedIntegerVersionScheme` no longer accepts any text.
- Regular expression schemes match the whole string, so a trailing newline is
  no longer accepted.
- Requires Python 3.11 or newer. Packaging moved from `setup.py` to
  `pyproject.toml`, with a uv, Task, pre-commit and GitHub Actions development
  environment.

### Fixed

- PEP 440 ordering: numbers in the pre, post and dev segments compared as text
  (`1.0a10 < 1.0a2`), development releases sorted after pre-releases
  (`1.0.dev1 > 1.0a1`), and `1.0c1 != 1.0rc1`.
- Invalid PEP 440 versions such as `1..2` were accepted.
- Bumping a release subfield past the end of the release (`1.2` bump `tiny`)
  did nothing instead of adding a number (`1.2.1`).
- Bumping a local label without a trailing number failed.
- `str()` appended to the scheme's shared `format_types` list.
- A debug `print()` wrote "list index out of range" to stdout while comparing.

## [0.5.0]

The last release with Python 2 support and a `setup.py`.
