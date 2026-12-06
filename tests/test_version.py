# SPDX-FileCopyrightText: 2026 Roy Wright
#
# SPDX-License-Identifier: MIT

"""The Version class: immutability, hashing, comparison rules, and scheme selection."""

from __future__ import annotations

import copy
import pickle

import pytest

from versio import (
    InvalidVersionError,
    Pep440VersionScheme,
    PerlVersionScheme,
    SemVerVersionScheme,
    Simple3VersionScheme,
    Simple4VersionScheme,
    Version,
)


def test_default_scheme_is_pep440() -> None:
    assert Version("1.2.3").scheme is Pep440VersionScheme


def test_set_supported_version_schemes() -> None:
    Version.set_supported_version_schemes((Simple3VersionScheme, Simple4VersionScheme))
    assert Version("1.2.3").scheme is Simple3VersionScheme
    assert Version("1.2.3.4").scheme is Simple4VersionScheme
    with pytest.raises(InvalidVersionError, match=r"A\.B\.C, A\.B\.C\.D"):
        Version("1.2")


def test_version_must_be_a_string() -> None:
    with pytest.raises(TypeError, match="must be a string"):
        Version(None)  # type: ignore[arg-type]
    with pytest.raises(TypeError, match="must be a string"):
        Version(1.2)  # type: ignore[arg-type]


def test_immutable() -> None:
    version = Version("1.2.3")
    with pytest.raises(AttributeError, match="immutable"):
        version.parts = ("2",)  # type: ignore[misc]
    with pytest.raises(AttributeError, match="immutable"):
        version.anything = 1
    with pytest.raises(AttributeError, match="immutable"):
        del version.parts
    assert str(version) == "1.2.3"


def test_bump_returns_a_new_version() -> None:
    version = Version("1.2.3")
    bumped = version.bump("minor")
    assert bumped is not version
    assert (str(version), str(bumped)) == ("1.2.3", "1.3.0")
    assert bumped.scheme is version.scheme


def test_hashable() -> None:
    versions = {Version("1.0"), Version("1.0.0"), Version("1.1")}
    assert len(versions) == 2
    assert {Version("1.0"): "a"}[Version("1.0.0")] == "a"


def test_pickle_and_copy() -> None:
    version = Version("1!2.3rc4+local")
    for clone in (pickle.loads(pickle.dumps(version)), copy.copy(version), copy.deepcopy(version)):
        assert clone == version
        assert hash(clone) == hash(version)
        assert str(clone) == str(version)


def test_repr() -> None:
    assert repr(Version("1.0")) == "Version('1.0', scheme=<Pep440Scheme 'pep440'>)"


def test_compare_with_strings() -> None:
    version = Version("1.0")
    assert version == "1.0.0"
    assert version != "1.1"
    assert version < "1.1"
    assert version <= "1.0"
    assert version > "1.0rc1"
    assert version >= "1.0"
    assert "1.1" > version  # noqa: SIM300 (testing the reflected comparison)


def test_compare_with_unparseable_strings_and_other_types() -> None:
    version = Version("1.0")
    assert version != "junk"
    assert not version == "junk"  # noqa: SIM201 (testing __eq__)
    assert version != 1.0
    assert version != None
    with pytest.raises(TypeError):
        assert version < "junk"
    with pytest.raises(TypeError):
        assert version < 5


def test_compare_across_schemes_is_not_supported() -> None:
    pep440 = Version("1.2.3")
    simple3 = Version("1.2.3", scheme=Simple3VersionScheme)
    assert pep440 != simple3
    with pytest.raises(TypeError):
        assert pep440 < simple3


def test_parts_are_a_tuple() -> None:
    assert Version("1.02", scheme=PerlVersionScheme).parts == ("1", "02")
    assert Version("1.2.3-rc.1+b", scheme=SemVerVersionScheme).parts == ("1", "2", "3", "rc.1", "b")


def test_scheme_repr_and_description() -> None:
    assert repr(SemVerVersionScheme) == "<SemVerScheme 'semver'>"
    assert "Semantic Versioning" in SemVerVersionScheme.description
    assert "PEP 440" in Pep440VersionScheme.description
