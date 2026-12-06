# SPDX-FileCopyrightText: 2013 Roy Wright
# SPDX-FileCopyrightText: 2026 Roy Wright
#
# SPDX-License-Identifier: MIT

"""The regular expression and split based schemes: Simple3/4/5, Perl, variable dotted, and custom schemes."""

from __future__ import annotations

import itertools
import re
from typing import Any

import pytest

from versio import (
    BumpError,
    EndOfSequenceError,
    InvalidVersionError,
    PerlVersionScheme,
    Simple3VersionScheme,
    Simple4VersionScheme,
    Simple5VersionScheme,
    VariableDottedIntegerVersionScheme,
    Version,
    VersionScheme,
    VersionSplitScheme,
)
from versio.version_scheme import AVersionScheme

SIMPLE3 = Simple3VersionScheme
SIMPLE4 = Simple4VersionScheme
SIMPLE5 = Simple5VersionScheme
PERL = PerlVersionScheme
DOTTED = VariableDottedIntegerVersionScheme


@pytest.mark.parametrize(
    ("scheme", "text", "expected"),
    [
        (SIMPLE3, "1.2.3", "1.2.3"),
        (SIMPLE4, "1.2.3.4", "1.2.3.4"),
        (SIMPLE5, "1.2.3.4.5", "1.2.3.4.5"),
        (SIMPLE5, "1.2.3.4", "1.2.3.4.0"),  # a missing Patch is filled in as 0
        (PERL, "1.02", "1.02"),
        (PERL, "10.302", "10.302"),
        (PERL, "1.2", "1.02"),
        (DOTTED, "1", "1"),
        (DOTTED, "1.2.3.4.5", "1.2.3.4.5"),
    ],
)
def test_round_trip(scheme: AVersionScheme, text: str, expected: str) -> None:
    assert str(Version(text, scheme=scheme)) == expected


@pytest.mark.parametrize(
    ("scheme", "text"),
    [
        *((SIMPLE3, text) for text in ("1.2", "1.2.", "1.2.3.", "1.2.3.4", "1.2.3\n", "a.b.c")),
        *((SIMPLE4, text) for text in ("1.2.3", "1.2.3.", "1.2.3.4.", "1.2.3.4.5")),
        *((SIMPLE5, text) for text in ("1.2.3", "1.2.3.", "1.2.3.4.", "1.2.3.4.5.", "1.2.3.4.5.6")),
        *((PERL, text) for text in ("1", "1.2.3")),
        *((DOTTED, text) for text in ("", "1.", "1.2.", ".1", "1..2", "abc", "1.a", "1.²")),
    ],
)
def test_invalid(scheme: AVersionScheme, text: str) -> None:
    assert not scheme.is_match(text)
    with pytest.raises(InvalidVersionError):
        Version(text, scheme=scheme)


@pytest.mark.parametrize(
    ("scheme", "ordered"),
    [
        (SIMPLE3, ["0.0.0", "0.0.1", "0.0.9", "0.3.0", "0.4.9", "1.0.0", "1.10.0", "2.0.11", "10.0.0", "999.999.999"]),
        (SIMPLE4, ["0.0.0.0", "0.0.0.9", "0.0.3.0", "0.1.10.0", "0.10.0.18", "1.0.0.1", "1.10.10.10", "10.10.10.10"]),
        (
            SIMPLE5,
            ["0.0.0.0.0", "0.0.0.0.9", "0.0.0.3.0", "0.0.1.10.0", "0.1.10.10.10", "1.1.0.0.1", "10.10.10.10.10"],
        ),
        (PERL, ["0.00", "0.01", "0.20", "0.90", "3.00", "3.04", "4.09", "10.00", "10.18", "999.999"]),
        (DOTTED, ["0", "1", "1.2", "1.3", "2.5", "2.10", "2.10.1", "2.10.10", "3", "3.0.1.0.1", "3.0.1.10", "999"]),
    ],
)
def test_ordering(scheme: AVersionScheme, ordered: list[str]) -> None:
    versions = [Version(text, scheme=scheme) for text in ordered]
    descending = versions[::-1]
    assert sorted(descending) == versions
    for lower, higher in itertools.pairwise(versions):
        assert lower < higher
        assert higher > lower
        assert lower <= higher
        assert higher >= lower
        assert lower != higher
        assert lower == Version(str(lower), scheme=scheme)


def test_dotted_trailing_zeros_are_equal() -> None:
    assert Version("1.2", scheme=DOTTED) == Version("1.2.0.0", scheme=DOTTED)
    assert hash(Version("1.2", scheme=DOTTED)) == hash(Version("1.2.0", scheme=DOTTED))
    assert Version("0", scheme=DOTTED) == Version("0.0", scheme=DOTTED)


@pytest.mark.parametrize(
    ("scheme", "text", "args", "expected"),
    [
        (SIMPLE3, "1.2.3", (), "1.2.4"),
        (SIMPLE3, "1.2.3", ("Minor",), "1.3.0"),
        (SIMPLE3, "1.4.0", ("tiny",), "1.4.1"),
        (SIMPLE3, "1.4.2", ("Major",), "2.0.0"),
        (SIMPLE4, "1.2.3.4", (), "1.2.3.5"),
        (SIMPLE4, "1.2.3.5", ("Minor",), "1.3.0.0"),
        (SIMPLE4, "1.3.1.0", ("Tiny2",), "1.3.1.1"),
        (SIMPLE5, "1.2.3.4.5", (), "1.2.3.4.6"),
        (SIMPLE5, "1.3.1.0.0", ("Build",), "1.3.1.1.0"),
        (SIMPLE5, "1.3.1.1.0", ("Patch",), "1.3.1.1.1"),
        (SIMPLE5, "1.3.1.1.1", ("Major",), "2.0.0.0.0"),
        (PERL, "1.09", (), "1.10"),
        (PERL, "1.99", ("major",), "2.00"),
    ],
)
def test_bump(scheme: AVersionScheme, text: str, args: tuple[Any, ...], expected: str) -> None:
    version = Version(text, scheme=scheme)
    assert str(version.bump(*args)) == expected
    assert str(version) == str(Version(text, scheme=scheme)), "bump must not change the version"


@pytest.mark.parametrize(
    ("text", "sequence", "expected"),
    [
        ("1", -1, "2"),
        ("1.2", -1, "1.3"),
        ("1.2.3.4.5", -1, "1.2.3.4.6"),
        ("1.2.4", 2, "1.2.5"),
        ("1.2.5", 1, "1.3.0"),
        ("1.3.0", 0, "2.0.0"),
        ("2.0.0", 3, "2.0.0.1"),
        ("2", 3, "2.0.0.1"),
        ("1.2.3.4.5", 3, "1.2.3.5.0"),
    ],
)
def test_dotted_bump(text: str, sequence: int, expected: str) -> None:
    assert str(Version(text, scheme=DOTTED).bump(sequence=sequence)) == expected


def test_regex_scheme_bump_sequence() -> None:
    assert str(Version("1.2.3", scheme=SIMPLE3).bump(sequence=1)) == "1.3.0"


@pytest.mark.parametrize(
    ("scheme", "text", "args", "match"),
    [
        (SIMPLE3, "1.2.3", ("",), "not a field"),
        (SIMPLE3, "1.2.3", ("foo",), "not a field"),
        (DOTTED, "1.2.3", ("major",), "no named fields"),
    ],
)
def test_bump_errors(scheme: AVersionScheme, text: str, args: tuple[Any, ...], match: str) -> None:
    with pytest.raises(BumpError, match=match):
        Version(text, scheme=scheme).bump(*args)


# A custom scheme with a label+number field, like Versio < 1.0's PEP 440 scheme

BUILD = VersionScheme(
    name="build",
    parse_regex=r"(\d+\.\d+)(-[a-z]+\d+)?(_\w+)?",
    parse_flags=re.ASCII,
    clear_value=None,
    format_str="{0}{1}{2}",
    fields=["release", "stage", "tag"],
    subfields={"release": ["major", "minor"]},
    sequences={"stage": ["-alpha", "-beta", "-gamma"], "tag": ["_"]},
    compare_order=[0, 1],
    compare_fill=["", "~", ""],
)


def build(text: str) -> Version:
    return Version(text, scheme=BUILD)


def test_custom_scheme_parse_and_format() -> None:
    assert build("1.2-beta3_x").parts == ("1.2", "-beta3", "_x")
    assert build("1.2").parts == ("1.2", None, None)
    assert str(build("1.2-beta3")) == "1.2-beta3"
    assert BUILD.description == "build"


def test_custom_scheme_compare_fill() -> None:
    # an absent stage ("~") sorts after any stage, and the tag is not compared
    assert build("1.2-gamma9") < build("1.2") == build("1.2_x")
    assert build("1.2-alpha1") < build("1.2-alpha10") < build("1.2-beta1")


@pytest.mark.parametrize(
    ("text", "args", "expected"),
    [
        ("1.2", ("minor",), "1.3"),
        ("1.2-alpha1_x", ("major",), "2.0"),
        ("1.2", ("stage",), "1.2-alpha1"),
        ("1.2-alpha1", ("stage", 0), "1.2-beta1"),
        ("1.2-alpha1", ("stage", 1), "1.2-alpha2"),
        ("1.2-alpha1_x", ("stage",), "1.2-alpha2"),
        ("1.2-alpha1", ("tag",), "1.2-alpha1_1"),
        ("1.2_7", ("tag",), "1.2_8"),
    ],
)
def test_custom_scheme_bump(text: str, args: tuple[Any, ...], expected: str) -> None:
    assert str(build(text).bump(*args)) == expected


def test_custom_scheme_promote() -> None:
    assert str(build("1.2-gamma1_x").bump("stage", 0, promote=True)) == "1.2"
    with pytest.raises(EndOfSequenceError):
        build("1.2-gamma1").bump("stage", 0)


@pytest.mark.parametrize(
    ("text", "args", "match"),
    [
        ("1.2-delta1", ("stage", 0), "not in the sequence"),
        ("1.2-alpha1", ("stage", 2), "out of range"),
        ("1.2-alpha1_x", ("tag",), 'Can not bump the tag value "_x"'),
    ],
)
def test_custom_scheme_bump_errors(text: str, args: tuple[Any, ...], match: str) -> None:
    with pytest.raises(BumpError, match=match):
        build(text).bump(*args)


def test_scheme_without_fields() -> None:
    scheme = VersionScheme(name="date", parse_regex=r"(\d{4})(\d{2})", clear_value="0", format_str="{0}{1}")
    version = Version("202612", scheme=scheme)
    assert version.parts == ("2026", "12")
    assert str(version.bump(sequence=1)) == "202613"
    with pytest.raises(BumpError, match="no fields"):
        version.bump()


def test_field_without_a_part() -> None:
    scheme = VersionScheme(
        name="short", parse_regex=r"(\d+)", clear_value="0", format_str="{0}", fields=["major", "minor"]
    )
    with pytest.raises(BumpError, match="no part"):
        Version("1", scheme=scheme).bump("minor")


def test_format_types_are_not_shared_or_changed() -> None:
    str(Version("1.2.3", scheme=SIMPLE3))
    assert SIMPLE3.format_types == ()
    assert PERL.format_types == (int, int)


def test_format_keeps_parts_the_cast_rejects() -> None:
    scheme = VersionScheme(name="x", parse_regex=r"(\w+)", clear_value=None, format_str="{0}", format_types=[int])
    assert str(Version("abc", scheme=scheme)) == "abc"


def test_split_scheme_with_other_separators() -> None:
    scheme = VersionSplitScheme(name="dashed", split_regex=r"-", join_str="-", part_regex=r"\w+")
    version = Version("2026-dec-5", scheme=scheme)
    assert str(version) == "2026-dec-5"
    assert str(version.bump()) == "2026-dec-6"
    assert Version("2026-dec-10", scheme=scheme) > version
    with pytest.raises(BumpError, match="non-numeric"):
        version.bump(sequence=1)
    assert str(Version.from_parts(scheme, ["2026", None])) == "2026-0"
    assert str(Version.from_parts(scheme, ["2026", None]).bump()) == "2026-1"
