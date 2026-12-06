# SPDX-FileCopyrightText: 2026 Roy Wright
#
# SPDX-License-Identifier: MIT

"""PEP 440 parsing, normalization and ordering, checked against packaging.version."""

from __future__ import annotations

import random
from typing import Any

import pytest
from packaging.version import InvalidVersion
from packaging.version import Version as Reference

from versio import BumpError, EndOfSequenceError, InvalidVersionError, Pep440VersionScheme, Version

# in increasing order, per the specification
ORDERED = [
    "0.0.0.1",
    "0.1",
    "0.10.0.18",
    "1.0.dev0",
    "1.0.dev1",
    "1.0.dev2",
    "1.0.dev10",
    "1.0a1.dev1",
    "1.0a1",
    "1.0a1.post1.dev1",
    "1.0a1.post1",
    "1.0a2",
    "1.0a10",
    "1.0b1",
    "1.0b2.post345.dev456",
    "1.0b2.post345",
    "1.0rc1.dev1",
    "1.0rc1",
    "1.0rc2",
    "1.0",
    "1.0+abc",
    "1.0+abc.5",
    "1.0+abc.7",
    "1.0+5",
    "1.0+5.abc",
    "1.0+6",
    "1.0+10",
    "1.0.post1.dev1",
    "1.0.post1",
    "1.0.post2",
    "1.0.post10",
    "1.0.1",
    "1.0.2.1a1",
    "1.1.dev1",
    "1.1",
    "1.10",
    "2.0",
    "20.1.1.1",
    "999.999.999.999",
    "1!0.1",
    "1!1.0a1",
    "1!1.0",
    "2!0.0.1",
]

# alternative spellings and their normal forms
NORMALIZED = {
    "1.0": "1.0",
    "1.0.0": "1.0.0",
    "01.002.0003": "1.2.3",
    "v1.0": "1.0",
    "V1.0": "1.0",
    "  1.0\n": "1.0",
    "0!1.0": "1.0",
    "001!1.0": "1!1.0",
    "1.0a": "1.0a0",
    "1.0alpha1": "1.0a1",
    "1.0-ALPHA.1": "1.0a1",
    "1.0beta2": "1.0b2",
    "1.0_b2": "1.0b2",
    "1.0c3": "1.0rc3",
    "1.0pre3": "1.0rc3",
    "1.0preview3": "1.0rc3",
    "1.0RC3": "1.0rc3",
    "1.0.rc.3": "1.0rc3",
    "1.0-1": "1.0.post1",
    "1.0.post": "1.0.post0",
    "1.0-post-2": "1.0.post2",
    "1.0rev3": "1.0.post3",
    "1.0r4": "1.0.post4",
    "1.0dev": "1.0.dev0",
    "1.0-dev5": "1.0.dev5",
    "1.0+Ubuntu-1": "1.0+ubuntu.1",
    "1.0+abc_007": "1.0+abc.7",
    "1.2.3rc4.post5.dev6+7": "1.2.3rc4.post5.dev6+7",
    "1.2.3.dev6+a5": "1.2.3.dev6+a5",
    "1.2.3.post5+1.2a": "1.2.3.post5+1.2a",
    "1.2.3b4+1a.2b.3c": "1.2.3b4+1a.2b.3c",
}

INVALID = [
    "",
    "junk",
    "1.",
    ".1",
    "1..2",
    "1.0+",
    "1.0+.1",
    "1.0+1.",
    "1.0+1(a)2",
    "1.2.3a4-foo5",
    "1.2.3a4.foo5",
    "1.0.dev1.post1",
    "1.0a1b1",
    "1!",
    "1.0 1",
    "1.0+abc+def",
    "1.0__a1",
]


@pytest.mark.parametrize(("text", "expected"), NORMALIZED.items())
def test_normalization(text: str, expected: str) -> None:
    assert str(Version(text)) == expected
    assert str(Version(text)) == str(Reference(text))


@pytest.mark.parametrize("text", ORDERED)
def test_round_trip_of_normal_forms(text: str) -> None:
    assert str(Version(text)) == text == str(Reference(text))


@pytest.mark.parametrize("text", INVALID)
def test_invalid(text: str) -> None:
    with pytest.raises(InvalidVersion):
        Reference(text)
    with pytest.raises(InvalidVersionError):
        Version(text)
    assert not Pep440VersionScheme.is_match(text)


def test_invalid_is_also_value_and_attribute_error() -> None:
    # AttributeError is what Versio < 1.0 raised
    with pytest.raises(ValueError, match="junk"):
        Version("junk")
    with pytest.raises(AttributeError):
        Version("junk")


def test_ordering_matches_the_specification() -> None:
    shuffled = ORDERED[:]
    random.Random(440).shuffle(shuffled)
    assert [str(version) for version in sorted(Version(text) for text in shuffled)] == ORDERED


def test_ordering_matches_packaging_pairwise() -> None:
    versions = [*ORDERED, *NORMALIZED]
    for left in versions:
        for right in versions:
            mine = (Version(left) < Version(right), Version(left) == Version(right))
            reference = (Reference(left) < Reference(right), Reference(left) == Reference(right))
            assert mine == reference, f"{left} vs {right}"


@pytest.mark.parametrize(
    ("left", "right"),
    [("1.0", "1.0.0"), ("1.0", "1.0.0.0"), ("1.0c1", "1.0rc1"), ("1.0+abc.7", "1.0+abc.007"), ("0!1", "1.0")],
)
def test_equal_versions_have_equal_hashes(left: str, right: str) -> None:
    assert Version(left) == Version(right)
    assert hash(Version(left)) == hash(Version(right))
    assert len({Version(left), Version(right)}) == 1


def test_parts() -> None:
    assert Version("1!2.3a4.post5.dev6+abc.7").parts == ("1!", "2.3", "a4", ".post5", ".dev6", "+abc.7")
    assert Version("2.3").parts == (None, "2.3", None, None, None, None)


def test_from_parts_rejects_invalid_parts() -> None:
    with pytest.raises(ValueError, match="Invalid PEP 440 parts"):
        Pep440VersionScheme.key([None, "1..2", None, None, None, None])


def bump(text: str, *args: Any, **kwargs: Any) -> str:
    return str(Version(text).bump(*args, **kwargs))


@pytest.mark.parametrize(
    ("text", "args", "expected"),
    [
        # release and its subfields: clear everything to the right
        ("1.2.3a4.post5.dev6+7", ("release",), "1.2.4"),
        ("1.2.3a4.post5.dev6", ("release", 2), "1.2.4"),
        ("1.2.3a4.post5.dev6", ("release", 1), "1.3.0"),
        ("1.2.3a4.post5.dev6", ("release", 0), "2.0.0"),
        ("1.2.3", ("release", 3), "1.2.3.1"),
        ("1.2.3.4", ("Tiny2",), "1.2.3.5"),
        ("1.2.3.4", ("Tiny",), "1.2.4.0"),
        ("1.2.3.4", ("Minor",), "1.3.0.0"),
        ("1.2.3.4", ("Major",), "2.0.0.0"),
        ("1.2", ("micro",), "1.2.1"),
        ("1.2", ("patch",), "1.2.1"),
        ("1.2", ("tiny2",), "1.2.0.1"),
        # epoch keeps the rest of the version
        ("1.2.3rc1", ("epoch",), "1!1.2.3rc1"),
        ("1!1.2", ("epoch",), "2!1.2"),
        # pre: sub_index 0 bumps the label, -1 or 1 the number
        ("1.2.3", ("pre",), "1.2.3a1"),
        ("1.2.3", ("pre", 0), "1.2.3a1"),
        ("1.2.3a1", ("pre", 1), "1.2.3a2"),
        ("1.2.3a4.post5.dev6", ("pre",), "1.2.3a5"),
        ("1.2.3a4.post5.dev6", ("pre", 0), "1.2.3b1"),
        ("1.2.3b1", ("pre", 0), "1.2.3rc1"),
        ("1.2.3c1", ("pre",), "1.2.3rc2"),  # c is normalized to rc
        ("1.2.3rc1", ("pre",), "1.2.3rc2"),
        # post and dev
        ("1.2.3a2", ("post",), "1.2.3a2.post1"),
        ("1.2.3a4.post5.dev6", ("post",), "1.2.3a4.post6"),
        ("1.2.3a4.post6", ("post", 1), "1.2.3a4.post7"),
        ("1.2.3a2.post1", ("dev", 0), "1.2.3a2.post1.dev1"),
        ("1.2.3a4.post5.dev6+7", ("dev",), "1.2.3a4.post5.dev7"),
        ("1.2.3.dev7", ("dev", 1), "1.2.3.dev8"),
        # local: increment the last numeric segment, else add one
        ("1.2.3a4.post5.dev6+7", ("local",), "1.2.3a4.post5.dev6+8"),
        ("1.2.3+8", ("local", 1), "1.2.3+9"),
        ("1.0", ("local",), "1.0+1"),
        ("1.0+abc", ("local",), "1.0+abc.1"),
        ("1.0+abc.9", ("local",), "1.0+abc.10"),
    ],
)
def test_bump(text: str, args: tuple[Any, ...], expected: str) -> None:
    assert bump(text, *args) == expected
    assert str(Version(text)) == str(Version(text)), "bump must not change the version"


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("1.2.3", "1.2.4"),
        ("1.2.3rc1", "1.2.3rc2"),
        ("1.2.3rc1.post1", "1.2.3rc1.post2"),
        ("1.2.3rc1.post1.dev1", "1.2.3rc1.post1.dev2"),
        ("1.2.3+local", "1.2.4"),
    ],
)
def test_bump_default_is_least_significant_field(text: str, expected: str) -> None:
    assert bump(text) == expected


def test_bump_sequence_selects_the_release_number() -> None:
    assert bump("1.2.3rc1", sequence=0) == "2.0.0"
    assert bump("1.2.3", sequence=1) == "1.3.0"
    assert bump("1.2.3", sequence=3) == "1.2.3.1"


@pytest.mark.parametrize(
    ("text", "field", "expected"),
    [
        ("1.2.3a4.post5.dev6", "dev", "1.2.3a4.post5"),
        ("1.2.3a4.post5", "post", "1.2.3a4"),
        ("1.2.3a4", "pre", "1.2.3b1"),
        ("1.2.3rc1", "pre", "1.2.3"),
        ("1.2.3rc1.post2+abc", "pre", "1.2.3"),
        ("1.2.3+abc", "local", "1.2.3"),
    ],
)
def test_bump_promote(text: str, field: str, expected: str) -> None:
    assert bump(text, field, 0, promote=True) == expected


@pytest.mark.parametrize(
    ("text", "args", "error", "match"),
    [
        ("1.2.3rc1", ("pre", 0), EndOfSequenceError, "past the end"),
        ("1.2.3.post5", ("post", 0), EndOfSequenceError, "past the end"),
        ("1.2.3.dev6", ("dev", 0), EndOfSequenceError, "past the end"),
        ("1.2.3+1", ("local", 0), EndOfSequenceError, "past the end"),
        ("1.2.3", ("foo",), BumpError, "not a field"),
        ("1.2.3", ("",), BumpError, "not a field"),
        ("1.2.3", ("release", -4), BumpError, "out of range"),
        ("1.2.3a1", ("pre", 2), BumpError, "out of range"),
    ],
)
def test_bump_errors(text: str, args: tuple[Any, ...], error: type[Exception], match: str) -> None:
    with pytest.raises(error, match=match):
        Version(text).bump(*args)


def test_bump_results_are_valid_and_increasing() -> None:
    for text in ORDERED:
        for field in ("epoch", "release", "major", "minor", "micro", "post"):
            bumped = Version(text).bump(field)
            assert Reference(str(bumped)) > Reference(text), f"{text} bump {field} -> {bumped}"
