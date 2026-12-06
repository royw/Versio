#!/usr/bin/env python3

# SPDX-FileCopyrightText: 2024 Roy Wright
# SPDX-FileCopyrightText: 2026 Roy Wright
#
# SPDX-License-Identifier: MIT

"""
Combine file name with method for all functions/methods with complex complexity B-F

Usage:

    uv run -- radon cc --show-complexity --min=A src/ --json | scripts/metrics_cc_filter.py

"""

from __future__ import annotations

import json
import re
import sys
from typing import Any, Sequence


def _branch_lines(branch: dict[str, Any]) -> list[str]:
    """Return the formatted line(s) for a single named radon tree branch."""
    name = branch["name"]
    if "classname" in branch:
        name = f"{branch['classname']}.{name}"
    result = [name]
    if "method" in branch:
        result.extend(_recurse_tree(branch["method"]))
    result[-1] = f"{result[-1]}:{branch['lineno']} {branch['rank']} ({branch['complexity']})"
    return result


def _recurse_tree(tree: list[dict[str, Any]]) -> list[str]:
    """Flatten a radon tree into formatted lines."""
    result: list[str] = []
    for branch in tree:
        if "name" in branch:
            result.extend(_branch_lines(branch))
    return result


def _load_data(argv: Sequence[str]) -> Any:
    """Load radon JSON from the file named in argv[1], or from stdin."""
    if len(argv) == 2:
        with open(argv[1]) as fp:
            return json.loads(fp.read())
    return json.loads(sys.stdin.read())


def _complexity_of(line: str) -> int:
    match = re.match(r".*\((\d+)\)$", line)
    assert match is not None
    return int(match.group(1))


def _is_complex(line: str) -> bool:
    match = re.match(r".*\((\d+)\)$", line)
    return match is not None and int(match[1]) > 5


def main(argv: Sequence[str]) -> int:
    data = _load_data(argv)

    lines: list[str] = []
    for filename in data.keys():
        lines.extend(f"{filename}:{method}" for method in _recurse_tree(data[filename]))

    lines.sort(reverse=True, key=_complexity_of)
    for line in filter(_is_complex, lines):
        print(line)

    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
