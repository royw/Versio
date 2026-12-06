<!--
SPDX-FileCopyrightText: 2013 Roy Wright
SPDX-FileCopyrightText: 2026 Roy Wright

SPDX-License-Identifier: MIT
-->

# Versio

[![CI](https://github.com/royw/Versio/actions/workflows/ci.yml/badge.svg?branch=master)](https://github.com/royw/Versio/actions/workflows/ci.yml)
[![Coverage](https://img.shields.io/endpoint?url=https%3A%2F%2Fraw.githubusercontent.com%2Froyw%2FVersio%2Fbadges%2Fcoverage.json)](https://github.com/royw/Versio/actions/workflows/coverage-badge.yml)
[![Docs](https://img.shields.io/badge/docs-GitHub%20Pages-blue)](https://royw.github.io/Versio/)
[![PyPI - Version](https://img.shields.io/pypi/v/Versio.svg)](https://pypi.org/project/Versio)
[![PyPI - Python Version](https://img.shields.io/pypi/pyversions/Versio.svg)](https://pypi.org/project/Versio)

End Of Life. As of 2024, you probably should be using
[PyPA's packaging](https://github.com/pypa/packaging)

_Latin, noun: a turning, change, version._

______________________________________________________________________

## Table of Contents

<!-- TOC -->

- [Versio](#versio)
  - [Table of Contents](#table-of-contents)
  - [Overview](#overview)
    - [Only need PEP 440? Use packaging](#only-need-pep-440-use-packaging)
  - [Installation](#installation)
  - [Usage](#usage)
    - [Parsing and comparing](#parsing-and-comparing)
    - [Bumping](#bumping)
    - [Choosing version schemes](#choosing-version-schemes)
    - [Defining your own version scheme](#defining-your-own-version-scheme)
  - [Version schemes](#version-schemes)
    - [PEP 440](#pep-440)
    - [Semantic Versioning](#semantic-versioning)
    - [Simple, Perl and variable dotted integer schemes](#simple-perl-and-variable-dotted-integer-schemes)
  - [Upgrading from Versio 0.x](#upgrading-from-versio-0x)
  - [Development](#development)
  - [License](#license)

<!-- /TOC -->

## Overview

Versio is a generic version class that supports several version schemes,
comparison, and version bumping (incrementing by part, for example bumping the
minor part of `1.2.3` yields `1.3.0`).

- **Version schemes**: PEP 440, Semantic Versioning 2.0.0, A.B.C, A.B.C.D,
  A.B.C.D.E, Perl style A.BB, any number of dotted integers, and your own.
- **Immutable and hashable**: bumping returns a new version, and versions can be
  used in sets and as dictionary keys.
- **Correct ordering**: PEP 440 parsing, normalization and ordering are tested
  against `packaging.version`, and SemVer against the precedence rules of the
  specification.
- **No dependencies**, fully typed, Python 3.11 and newer.

### Only need PEP 440? Use packaging

If you only need to parse, normalize and compare PEP 440 versions (Python
package versions), use
[`packaging.version`](https://packaging.pypa.io/en/stable/version.html) from
the PyPA's [packaging](https://pypi.org/project/packaging/) library. It is the
reference implementation used by pip, and you very likely have it installed
already:

```python
from packaging.version import Version

assert Version("1.0.dev1") < Version("1.0a1") < Version("1.0")
```

Use Versio when you also need to **bump** versions, or to work with **version
schemes other than PEP 440**.

## Installation

```console
pip install Versio
```

## Usage

### Parsing and comparing

```python
from versio import Version

v = Version("1.2.3rc1")
print(v)  # 1.2.3rc1

# PEP 440 ordering
assert Version("1.0.dev1") < Version("1.0a1") < Version("1.0a10") < Version("1.0rc1") < Version("1.0")
assert Version("1.0") < Version("1.0.post1") < Version("1.0.1")

# PEP 440 normalization
print(Version("v1.0-RC1"))  # 1.0rc1
assert Version("1.0") == Version("1.0.0")

# versions compare with strings, which are parsed with the version's scheme
assert Version("1.0") < "1.1"

# versions are hashable
assert len({Version("1.0"), Version("1.0.0")}) == 1

print(sorted(Version(s) for s in ["1.0", "1.0rc1", "0.9", "1.0.post1"]))
# [Version('0.9', ...), Version('1.0rc1', ...), Version('1.0', ...), Version('1.0.post1', ...)]
```

A string that the scheme(s) can not parse raises `InvalidVersionError` (a
`ValueError`):

```python
from versio import InvalidVersionError, Version

try:
    Version("not a version")
except InvalidVersionError as ex:
    print(ex)  # Can not parse "not a version" with the version scheme(s): pep440
```

### Bumping

Versions are immutable: `bump()` returns a new version. Bumping a field clears
the fields to its right.

```python
from versio import Version

v = Version("1.2.3")
print(v.bump("minor"))  # 1.3.0
print(v)  # 1.2.3, unchanged
print(v.bump())  # 1.2.4, the least significant field
print(v.bump("pre"))  # 1.2.3a1
print(Version("1.2.3a1").bump("pre", 0))  # 1.2.3b1, sub_index 0 bumps the label
print(Version("1.2.3b1").bump("pre"))  # 1.2.3b2, the default bumps the number
print(Version("1.2.3rc1").bump("pre", 0, promote=True))  # 1.2.3, past "rc" promotes to the release
print(Version("1.2").bump("micro"))  # 1.2.1
print(Version("1.2.3").bump(sequence=0))  # 2.0.0, by position
```

A bump that is not possible raises `BumpError` (a `ValueError`), for example an
unknown field, or bumping the `rc` label without `promote=True`.

### Choosing version schemes

Without a scheme, a version is parsed with the first scheme in
`Version.supported_version_schemes` that can parse it. By default that is just
PEP 440.

```python
from versio import SemVerVersionScheme, Simple3VersionScheme, Version

# a scheme for one version
v = Version("1.2.3-rc.1+build.5", scheme=SemVerVersionScheme)
print(v.bump("prerelease"))  # 1.2.3-rc.2

# or the schemes tried for every version
Version.set_supported_version_schemes([SemVerVersionScheme, Simple3VersionScheme])
```

Versions of different schemes can not be compared: `==` is False and `<`
raises `TypeError`.

### Defining your own version scheme

A `VersionScheme` is defined by a regular expression with one group per field:

```python
from versio import Version, VersionScheme

build_scheme = VersionScheme(
    name="build",
    parse_regex=r"(\d+\.\d+)(-[a-z]+\d+)?",  # one group per field
    clear_value=None,  # the value of fields to the right of a bumped field
    format_str="{0}{1}",  # reassembles the parts
    fields=["release", "stage"],
    subfields={"release": ["major", "minor"]},  # the dotted numbers within a field
    sequences={"stage": ["-alpha", "-beta"]},  # a field's labels, in bump order
    compare_fill=["", "~"],  # compared in place of an absent field: "~" sorts last
)

v = Version("1.2-alpha3", scheme=build_scheme)
print(v.bump("stage", 0))  # 1.2-beta1
print(v.bump("minor"))  # 1.3
assert Version("1.2-beta1", scheme=build_scheme) < Version("1.2", scheme=build_scheme)
```

Keep the regular expression, the format string and the field list consistent:
for N fields the regular expression needs N groups and the format string N
arguments. For a variable number of segments use `VersionSplitScheme`, and for
anything else subclass `AVersionScheme`.

## Version schemes

| Scheme | Example | Fields |
| ------------------------------------ | ------------------------ | --------------------------------------------------------- |
| `Pep440VersionScheme` (the default) | `1!2.0.1rc1.post2+local` | epoch, release (major, minor, micro), pre, post, dev, local |
| `SemVerVersionScheme` | `1.2.3-rc.1+build.5` | major, minor, patch, prerelease, build |
| `Simple3VersionScheme` | `1.2.3` | major, minor, tiny |
| `Simple4VersionScheme` | `1.2.3.4` | major, minor, tiny, tiny2 |
| `Simple5VersionScheme` | `1.2.3.4.5` | major, minor, tiny, build, patch |
| `PerlVersionScheme` | `1.02` | major, minor |
| `VariableDottedIntegerVersionScheme` | `1.2.3.4.5.6` | none, bump by `sequence` |

Field names are case insensitive.

### PEP 440

The
[PyPA version specifiers](https://packaging.python.org/en/latest/specifications/version-specifiers/)
(originally PEP 440): `[N!]N(.N)*[{a|b|rc}N][.postN][.devN][+local]`.

- Every spelling the specification allows is accepted and normalized: case,
  `-`/`_`/`.` separators, `alpha`/`beta`/`c`/`pre`/`preview`, `rev`/`r`,
  implicit numbers (`1.0.post` is `1.0.post0`, `1.0-1` is `1.0.post1`), a
  leading `v`, and surrounding whitespace.
- Bumping `release` (or `major`, `minor`, `micro`) clears pre, post, dev and
  local. A subfield past the end adds numbers: `1.2` bump `micro` is `1.2.1`.
- Bumping `epoch` keeps the rest of the version.
- For `pre`, `post`, `dev` and `local`, `sub_index` 0 bumps the label (`a` →
  `b` → `rc`) and -1 (the default) bumps the number. Starting a pre-release on a
  final release (`1.0` → `1.0a1`) gives a lower version, so you usually bump the
  release too.
- The default field is the least significant of dev, post and pre that is
  present, else the last release number.

### Semantic Versioning

[Semantic Versioning 2.0.0](https://semver.org/):
`MAJOR.MINOR.PATCH[-PRERELEASE][+BUILD]`.

- Precedence follows the specification, and build metadata is ignored, so
  `1.0.0+a == 1.0.0+b`.
- Bumping major, minor or patch removes the prerelease and build.
- Bumping prerelease (or build) increments its last identifier when numeric,
  else appends `.1`: `rc` → `rc.1` → `rc.2`.
- The default field is prerelease when present, else patch.

### Simple, Perl and variable dotted integer schemes

- `Simple5VersionScheme` also accepts four numbers, filling in the fifth as 0:
  `1.2.3.4` is `1.2.3.4.0`.
- `PerlVersionScheme` formats the minor number with at least two digits: `1.2`
  is `1.02`.
- `VariableDottedIntegerVersionScheme` treats missing segments as zero, so
  `1.2 == 1.2.0`, and bumps by position: `Version("1.2", scheme=...).bump(sequence=3)`
  is `1.2.0.1`.

## Upgrading from Versio 0.x

Versio 1.0 has breaking changes:

- **Versions are immutable.** `bump()` returns a new version instead of changing
  the version and returning True or False. Replace `v.bump("minor")` with
  `v = v.bump("minor")`.
- **Errors raise.** A bump that is not possible raises `BumpError` instead of
  returning False. A version that can not be parsed raises
  `InvalidVersionError`, which is still an `AttributeError` (as before) as well
  as a `ValueError`. A version that is not a string raises `TypeError`.
- **PEP 440 versions are normalized.** `1.0c1` is `1.0rc1`, and `1.0-1`,
  `1.0.a1` and `v1.0` are now valid. The pre-release sequence is `a`, `b`, `rc`.
  `Version.parts` starts with the new epoch field, and the parts are a tuple.
- **The default bump field of PEP 440** is the least significant of dev, post
  and pre that is present, else the last release number (it was local).
- **Comparisons** only work between versions of the same scheme, or with
  strings. Other types are no longer parsed with `str()`.
- Python 3.11 or newer is required.

See the [changelog](CHANGELOG.md) for everything that changed.

## Development

See the [Developer README](DEV-README.md). In short, with
[Task](https://taskfile.dev/) and [uv](https://docs.astral.sh/uv/) installed:

```console
git clone https://github.com/royw/Versio.git
cd Versio
task env:install
task make
```

## License

Versio is distributed under the terms of the
[MIT](https://spdx.org/licenses/MIT.html) license.
