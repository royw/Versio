#!/usr/bin/env python3

# SPDX-FileCopyrightText: 2024 Roy Wright
# SPDX-FileCopyrightText: 2026 Roy Wright
#
# SPDX-License-Identifier: MIT
"""Environment setup and cleanup helpers for go-task Taskfiles."""

from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
from pathlib import Path


def cmd_rm_rf(path: str) -> int:
    """Remove a file or directory recursively."""
    p = Path(path)
    if not p.exists():
        return 0

    try:
        if p.is_dir():
            shutil.rmtree(p)
        else:
            p.unlink()
    except OSError:
        return 1
    return 0


def cmd_pip_installer_version(path: str) -> int:
    """Print pipx-like tool version.

    Attempts to run the tool specified by `path` (expected: pipxu). If that
    tool is missing or fails to run, falls back to `pipx`.
    """

    def try_tool(name: str) -> bool:
        if shutil.which(name) is None:
            return False
        proc = subprocess.run([name, "--version"], check=False)
        return proc.returncode == 0

    if try_tool(path):
        return 0

    if try_tool("pipx"):
        return 0

    sys.stderr.write("ERROR: Neither pipxu nor pipx are available\n")
    return 1


def _remove_pycache_dirs(root: Path) -> bool:
    """Remove all __pycache__ directories under root."""
    ok = True
    for d in root.rglob("__pycache__"):
        if not d.is_dir():
            continue
        if cmd_rm_rf(str(d)) != 0:
            ok = False
    return ok


def _remove_pyc_files(root: Path) -> bool:
    """Remove all .pyc files under root."""
    ok = True
    for f in root.rglob("*.pyc"):
        if not f.is_file():
            continue
        try:
            f.unlink()
        except OSError:
            ok = False
    return ok


def cmd_clean_bytecodes(path: str) -> int:
    """Remove Python bytecode files and __pycache__ directories."""
    root = Path(path)
    ok = _remove_pycache_dirs(root)
    ok = _remove_pyc_files(root) and ok
    return 0 if ok else 1


def cmd_clean(path: str) -> int:
    """Remove bytecodes and common build/cache directories."""
    root = Path(path)
    if cmd_clean_bytecodes(path) != 0:
        return 1

    for extra in [".mypy_cache", ".pytest_cache", "dist", "build", "site"]:
        if cmd_rm_rf(str(root / extra)) != 0:
            return 1

    return 0


def main(argv: list[str]) -> int:
    """Main entry point for the task-env-helper script."""
    parser = argparse.ArgumentParser(prog="task-env-helper.py")
    sub = parser.add_subparsers(dest="command", required=True)

    dispatch = {
        "rm-rf": cmd_rm_rf,
        "pip-installer-version": cmd_pip_installer_version,
        "clean": cmd_clean,
        "clean-bytecodes": cmd_clean_bytecodes,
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
