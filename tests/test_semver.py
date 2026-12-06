# SPDX-FileCopyrightText: 2026 Roy Wright
#
# SPDX-License-Identifier: MIT

"""Semantic Versioning 2.0.0 scheme."""

from __future__ import annotations

import random

import pytest

from versio import BumpError, InvalidVersionError, SemVerVersionScheme, Version


def semver(text: str) -> Version:
    return Version(text, scheme=SemVerVersionScheme)


# the precedence example from https://semver.org/#spec-item-11, extended
ORDERED = [
    "0.9.9",
    "1.0.0-0",
    "1.0.0-0.3.7",
    "1.0.0-alpha",
    "1.0.0-alpha.1",
    "1.0.0-alpha.beta",
    "1.0.0-beta",
    "1.0.0-beta.2",
    "1.0.0-beta.11",
    "1.0.0-rc.1",
    "1.0.0",
    "1.0.1",
    "1.2.0",
    "1.10.0",
    "2.0.0",
    "10.0.0",
]

VALID = [*ORDERED, "1.0.0+build.1", "1.0.0-alpha+001", "1.0.0-x-y-z.--", "1.0.0+21AF26D3----117B344092BD"]

INVALID = ["1", "1.2", "1.2.3.4", "01.2.3", "1.02.3", "1.2.03", "1.2.3-", "1.2.3-01", "1.2.3+", "1.2.3-a..b", "v1.2.3"]


@pytest.mark.parametrize("text", VALID)
def test_round_trip(text: str) -> None:
    assert str(semver(text)) == text


@pytest.mark.parametrize("text", INVALID)
def test_invalid(text: str) -> None:
    assert not SemVerVersionScheme.is_match(text)
    with pytest.raises(InvalidVersionError):
        semver(text)


def test_precedence() -> None:
    shuffled = ORDERED[:]
    random.Random(200).shuffle(shuffled)
    assert [str(version) for version in sorted(semver(text) for text in shuffled)] == ORDERED


def test_build_metadata_is_ignored_for_precedence() -> None:
    assert semver("1.0.0+a") == semver("1.0.0+b")
    assert hash(semver("1.0.0+a")) == hash(semver("1.0.0"))
    assert semver("1.0.0-rc.1+a") < semver("1.0.0+b")


@pytest.mark.parametrize(
    ("text", "field", "expected"),
    [
        ("1.2.3", "major", "2.0.0"),
        ("1.2.3", "Minor", "1.3.0"),
        ("1.2.3", "patch", "1.2.4"),
        ("1.2.3-rc.1+build.5", "patch", "1.2.4"),
        ("1.2.3-rc.1+build.5", "prerelease", "1.2.3-rc.2"),
        ("1.2.3-rc", "prerelease", "1.2.3-rc.1"),
        ("1.2.3-1", "prerelease", "1.2.3-2"),
        ("1.2.3+build.5", "build", "1.2.3+build.6"),
        ("1.2.3-rc.1+build", "build", "1.2.3-rc.1+build.1"),
        ("1.2.3", None, "1.2.4"),
        ("1.2.3-beta.9", None, "1.2.3-beta.10"),
    ],
)
def test_bump(text: str, field: str | None, expected: str) -> None:
    assert str(semver(text).bump(field)) == expected


def test_bump_sequence() -> None:
    assert str(semver("1.2.3").bump(sequence=0)) == "2.0.0"
    assert str(semver("1.2.3").bump(sequence=1)) == "1.3.0"
    assert str(semver("1.2.3").bump(sequence=2)) == "1.2.4"
    with pytest.raises(BumpError, match="out of range"):
        semver("1.2.3").bump(sequence=3)


@pytest.mark.parametrize(("text", "field"), [("1.2.3", "prerelease"), ("1.2.3", "build"), ("1.2.3", "epoch")])
def test_bump_errors(text: str, field: str) -> None:
    with pytest.raises(BumpError):
        semver(text).bump(field)
