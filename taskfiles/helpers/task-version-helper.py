#!/usr/bin/env python3

# SPDX-FileCopyrightText: 2024 Roy Wright
# SPDX-FileCopyrightText: 2026 Roy Wright
#
# SPDX-License-Identifier: MIT
"""Version management helpers for go-task Taskfiles."""

from __future__ import annotations

import argparse
import sys
import tomllib
from collections.abc import Mapping
from pathlib import Path


def _read_toml(path: Path) -> dict[str, object]:
    """Read and parse a TOML file."""
    with path.open("rb") as f:
        return tomllib.load(f)


def _project_version(data: Mapping[str, object]) -> str:
    """Extract the project version string from parsed pyproject data."""
    project = data.get("project")
    if not isinstance(project, Mapping):
        return ""

    version = project.get("version")
    if not isinstance(version, str):
        return ""

    return version


def cmd_version(pyproject_path: str) -> int:
    """Print the project version."""
    version = _project_version(_read_toml(Path(pyproject_path)))
    if not version:
        return 1

    sys.stdout.write(f"{version}\n")
    return 0


def cmd_current(pyproject_path: str) -> int:
    """Print the project version prefixed with 'v'."""
    version = _project_version(_read_toml(Path(pyproject_path)))
    if not version:
        return 1

    sys.stdout.write(f"v{version}\n")
    return 0


def main(argv: list[str]) -> int:
    """Main entry point for the task-version-helper script."""
    parser = argparse.ArgumentParser(prog="task-version-helper.py")
    sub = parser.add_subparsers(dest="command", required=True)

    dispatch = {
        "version": cmd_version,
        "current": cmd_current,
    }

    for command in dispatch:
        p = sub.add_parser(command)
        p.add_argument("pyproject", nargs="?", default="pyproject.toml")

    args = parser.parse_args(argv)

    handler = dispatch.get(args.command)
    if handler is None:
        return 2

    return handler(args.pyproject)


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
