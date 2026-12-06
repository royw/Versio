# SPDX-FileCopyrightText: 2026 Roy Wright
#
# SPDX-License-Identifier: MIT

from __future__ import annotations

from collections.abc import Iterator

import pytest

from versio.version import Version


@pytest.fixture(autouse=True)
def _restore_supported_version_schemes() -> Iterator[None]:
    """Tests may change the class level supported schemes, so restore them after each test."""
    saved = list(Version.supported_version_schemes)
    yield
    Version.set_supported_version_schemes(saved)
