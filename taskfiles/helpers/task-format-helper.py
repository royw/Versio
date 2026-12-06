#!/usr/bin/env python3

# SPDX-FileCopyrightText: 2024 Roy Wright
# SPDX-FileCopyrightText: 2026 Roy Wright
#
# SPDX-License-Identifier: MIT
"""Code and markdown formatting helpers for go-task Taskfiles."""

from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
from collections.abc import Iterable
from pathlib import Path


def _has_glob_chars(value: str) -> bool:
    """Return True if the string contains glob metacharacters."""
    return any(ch in value for ch in "*?[")


def _iter_paths_from_spec(path_spec: str) -> Iterable[Path]:
    """Yield paths matching a spec, interpreting globs if present."""
    if _has_glob_chars(path_spec):
        yield from Path().glob(path_spec)
        return

    p = Path(path_spec)
    if p.exists():
        yield p


def _iter_dir_files(directory: Path) -> Iterable[Path]:
    """Yield all files below a directory, recursively."""
    yield from (f for f in directory.rglob("*") if f.is_file())


def _files_of_path(p: Path) -> Iterable[Path]:
    """Return the file itself, the files below a directory, or nothing."""
    if p.is_file():
        return [p]
    if p.is_dir():
        return _iter_dir_files(p)
    return []


def _iter_files_from_spec(path_spec: str) -> Iterable[Path]:
    """Yield all files matching a path spec, recursing into directories."""
    for p in _iter_paths_from_spec(path_spec):
        yield from _files_of_path(p)


def _split_specs(specs: str) -> list[str]:
    """Split a whitespace-delimited string into non-empty path specs."""
    return [s for s in (specs or "").split() if s]


def _iter_files_from_specs(specs: str) -> Iterable[Path]:
    """Yield all files matching any of the whitespace-delimited path specs."""
    for spec in _split_specs(specs):
        yield from _iter_files_from_spec(spec)


def cmd_ensure_uv_tool(path: str) -> int:
    """Ensure a uv tool is installed, installing it if missing."""
    if shutil.which(path) is not None:
        return 0

    proc = subprocess.run(["uv", "tool", "install", path], check=False)
    return proc.returncode


def _strip_line(line: str) -> str:
    """Strip trailing whitespace from a line, preserving its newline ending."""
    for ending in ("\r\n", "\n"):
        if line.endswith(ending):
            return line[: -len(ending)].rstrip() + ending
    return line.rstrip()


def _strip_trailing_whitespace_in_file(path: Path) -> bool:
    """Strip trailing whitespace from a file. Return True if modified."""
    try:
        original = path.read_text(encoding="utf-8")
    except OSError:
        return False

    updated = "".join(_strip_line(line) for line in original.splitlines(keepends=True))
    if updated == original:
        return False

    try:
        path.write_text(updated, encoding="utf-8")
    except OSError:
        return False

    return True


def cmd_strip_trailing_whitespace(path: str) -> int:
    """Strip trailing whitespace from all files matching the path spec."""
    for f in _iter_files_from_specs(path):
        _strip_trailing_whitespace_in_file(f)

    return 0


def cmd_run_mdformat(path: str) -> int:
    """Run mdformat on all files matching the path spec."""
    files = [str(f) for f in _iter_files_from_specs(path)]

    if not files:
        return 0

    proc = subprocess.run(["uv", "tool", "run", "mdformat", *files], check=False)
    return proc.returncode


def cmd_format_markdown(path: str) -> int:
    """Format markdown files: strip trailing whitespace then run mdformat."""
    if cmd_ensure_uv_tool("mdformat") != 0:
        return 1

    if cmd_strip_trailing_whitespace(path) != 0:
        return 1

    return cmd_run_mdformat(path)


def main(argv: list[str]) -> int:
    """Main entry point for the task-format-helper script."""
    parser = argparse.ArgumentParser(prog="task-format-helper.py")
    sub = parser.add_subparsers(dest="command", required=True)

    dispatch = {
        "ensure-uv-tool": cmd_ensure_uv_tool,
        "strip-trailing-whitespace": cmd_strip_trailing_whitespace,
        "run-mdformat": cmd_run_mdformat,
        "format-markdown": cmd_format_markdown,
    }

    for command in dispatch:
        p = sub.add_parser(command)
        p.add_argument("path")

    args = parser.parse_args(argv)

    handler = dispatch.get(args.command)
    if handler is None:
        return 2

    return handler(args.path)


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
