#!/usr/bin/env python3

# SPDX-FileCopyrightText: 2024 Roy Wright
# SPDX-FileCopyrightText: 2026 Roy Wright
#
# SPDX-License-Identifier: MIT
"""Project metrics helpers for go-task Taskfiles."""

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


def cmd_src_paths(pyproject_path: str) -> int:
    """Print the src-paths value from pyproject.toml dev-metrics config."""
    data = _read_toml(Path(pyproject_path))
    tool = data.get("tool")
    if not isinstance(tool, Mapping):
        tool = {}

    dev_metrics = tool.get("dev-metrics")
    if not isinstance(dev_metrics, Mapping):
        dev_metrics = {}

    value = dev_metrics.get("src-paths")
    if not isinstance(value, str):
        value = "src/"
    sys.stdout.write(f"{value}\n")
    return 0


def main(argv: list[str]) -> int:
    """Main entry point for the task-metrics-helper script."""
    parser = argparse.ArgumentParser(prog="task-metrics-helper.py")
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("src-paths")
    p.add_argument("pyproject", nargs="?", default="pyproject.toml")

    args = parser.parse_args(argv)

    if args.command == "src-paths":
        return cmd_src_paths(args.pyproject)

    return 2


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
