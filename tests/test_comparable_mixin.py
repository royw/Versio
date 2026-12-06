# SPDX-FileCopyrightText: 2026 Roy Wright
#
# SPDX-License-Identifier: MIT

from __future__ import annotations

import pytest

from versio.comparable_mixin import ComparableMixin


class Number(ComparableMixin):
    def __init__(self, value: int) -> None:
        self.value = value

    def _cmpkey(self) -> int:
        return self.value


def test_comparisons() -> None:
    one, two = Number(1), Number(2)
    assert one < two
    assert one <= two
    assert two > one
    assert two >= one
    assert one != two
    assert one == Number(1)


def test_hash_follows_the_key() -> None:
    assert hash(Number(1)) == hash(Number(1))
    assert len({Number(1), Number(1), Number(2)}) == 2


def test_not_comparable_with_objects_without_a_key() -> None:
    assert Number(1) != object()
    with pytest.raises(TypeError):
        assert Number(1) < object()


def test_cmpkey_must_be_implemented() -> None:
    with pytest.raises(NotImplementedError):
        hash(ComparableMixin())
