#!/usr/bin/env python3

# SPDX-FileCopyrightText: 2024 Roy Wright
# SPDX-FileCopyrightText: 2026 Roy Wright
#
# SPDX-License-Identifier: MIT
"""Documentation build and generation helpers for go-task Taskfiles."""

from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
from pathlib import Path


def _run_in_project_env(script: Path, *args: str) -> int:
    """Run a script with the project's Python, so the tools it runs (pytest, radon, pylint)
    are the project's: helpers themselves run on whatever python is on the PATH."""
    proc = subprocess.run(["uv", "run", "python", str(script), *args], check=False)
    return proc.returncode


def cmd_generate_tests(path: str) -> int:
    """Generate test documentation."""
    script = Path(path)
    if not script.is_file():
        sys.stdout.write("WARNING: scripts/generate_test_docs.py not found, skipping test documentation generation\n")
        return 0

    return _run_in_project_env(script)


def _should_filter_line(line: str) -> bool:
    """Return True if the build output line is noisy MERMAID2 chatter."""
    if "MERMAID2" not in line:
        return False
    if "Found superfences config" in line:
        return True
    if "Initialization arguments" in line:
        return True
    return "Using javascript library" in line


def cmd_zensical_build(path: str) -> int:
    """Build the documentation using zensical."""
    extra_args = []
    if path:
        extra_args = path.split()

    proc = subprocess.Popen(
        ["uv", "run", "zensical", "build", "--strict", *extra_args],
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
    )
    assert proc.stdout is not None

    for line in proc.stdout:
        if _should_filter_line(line):
            continue
        sys.stdout.write(line)

    return proc.wait()


def cmd_generate_metrics(path: str) -> int:
    """Generate metrics documentation."""
    script = Path(path)
    if not script.is_file():
        sys.stdout.write("WARNING: scripts/dev-metrics.py not found, skipping metrics generation\n")
        return 0

    return _run_in_project_env(script, "--markdown", "docs/generated/metrics.md")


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


def main(argv: list[str]) -> int:
    """Main entry point for the task-docs-helper script."""
    parser = argparse.ArgumentParser(prog="task-docs-helper.py")
    sub = parser.add_subparsers(dest="command", required=True)

    dispatch = {
        "generate-tests": cmd_generate_tests,
        "generate-metrics": cmd_generate_metrics,
        "zensical-build": cmd_zensical_build,
        "rm-rf": cmd_rm_rf,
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
