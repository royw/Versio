#!/usr/bin/env python3

# SPDX-FileCopyrightText: 2024 Roy Wright
# SPDX-FileCopyrightText: 2026 Roy Wright
#
# SPDX-License-Identifier: MIT
"""General-purpose helpers for go-task Taskfiles."""

from __future__ import annotations

import argparse
import stat
import sys
import tomllib
from collections.abc import Mapping
from datetime import datetime
from pathlib import Path

_PERMISSION_BITS: tuple[tuple[int, str], ...] = (
    (stat.S_IRUSR, "r"),
    (stat.S_IWUSR, "w"),
    (stat.S_IXUSR, "x"),
    (stat.S_IRGRP, "r"),
    (stat.S_IWGRP, "w"),
    (stat.S_IXGRP, "x"),
    (stat.S_IROTH, "r"),
    (stat.S_IWOTH, "w"),
    (stat.S_IXOTH, "x"),
)


def _file_kind_char(mode: int) -> str:
    """Return the ls-style file type character for a file mode."""
    if stat.S_ISDIR(mode):
        return "d"
    if stat.S_ISLNK(mode):
        return "l"
    return "-"


def _mode_to_string(mode: int) -> str:
    """Convert a file mode integer to an ls-style permission string."""
    perms = "".join(char if mode & bit else "-" for bit, char in _PERMISSION_BITS)
    return _file_kind_char(mode) + perms


def _format_mtime(ts: float) -> str:
    """Format a timestamp as YYYY-MM-DD HH:MM."""
    dt = datetime.fromtimestamp(ts)
    return dt.strftime("%Y-%m-%d %H:%M")


def cmd_ls_al(path: str) -> int:
    """List directory contents in long format."""
    p = Path(path)
    if not p.exists():
        sys.stderr.write(f"Path not found: {path}\n")
        return 1

    entries = sorted(p.iterdir(), key=lambda x: x.name) if p.is_dir() else [p]

    for e in entries:
        try:
            st = e.lstat()
        except OSError:
            continue

        mode = _mode_to_string(st.st_mode)
        size = st.st_size
        mtime = _format_mtime(st.st_mtime)
        sys.stdout.write(f"{mode} {size:>10} {mtime} {e.name}\n")

    return 0


def _split_specs(specs: str) -> list[str]:
    """Split a whitespace-delimited string into non-empty path specs."""
    return [s for s in (specs or "").split() if s]


def cmd_tests_core(specs: str) -> int:
    """Print space-separated list of test directories that exist."""
    existing: list[str] = []
    for s in _split_specs(specs):
        if Path(s).is_dir():
            existing.append(s)

    sys.stdout.write(" ".join(existing))
    return 0


def cmd_python_versions(path: str) -> int:
    """Print space-separated Python versions from a versions file."""
    p = Path(path)
    if not p.exists():
        sys.stderr.write(f"Path not found: {path}\n")
        return 1

    lines = p.read_text(encoding="utf-8").splitlines()
    versions = [ln.strip() for ln in lines if ln.strip()]
    sys.stdout.write(" ".join(versions))
    return 0


def cmd_python_version(path: str) -> int:
    """Print the first Python version from a version file."""
    p = Path(path)
    if not p.exists():
        sys.stderr.write(f"Path not found: {path}\n")
        return 1

    for line in p.read_text(encoding="utf-8").splitlines():
        value = line.strip()
        if value:
            sys.stdout.write(value)
            return 0

    return 1


def cmd_app_name(pyproject_path: str) -> int:
    """Print the project name from pyproject.toml, with hyphens replaced by underscores."""
    p = Path(pyproject_path)
    if not p.exists():
        sys.stderr.write(f"Path not found: {pyproject_path}\n")
        return 1

    with p.open("rb") as f:
        data = tomllib.load(f)

    project = data.get("project")
    if not isinstance(project, Mapping):
        return 1

    name = project.get("name")
    if not isinstance(name, str):
        return 1

    sys.stdout.write(name.replace("-", "_"))
    return 0


def main(argv: list[str]) -> int:
    """Main entry point for the task-helper script."""
    parser = argparse.ArgumentParser(prog="task-helper.py")
    sub = parser.add_subparsers(dest="command", required=True)

    dispatch = {
        "ls-al": cmd_ls_al,
        "tests-core": cmd_tests_core,
        "app-name": cmd_app_name,
        "python-version": cmd_python_version,
        "python-versions": cmd_python_versions,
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
