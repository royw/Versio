#!/usr/bin/env python3

# SPDX-FileCopyrightText: 2026 Roy Wright
#
# SPDX-License-Identifier: MIT
"""Release helpers for go-task Taskfiles.

prepare-changelog VERSION DATE [--changelog FILE]
    Move the [Unreleased] section's entries under a new "## [VERSION] - DATE" heading,
    dropping "###" headings that have no entries, and start a new [Unreleased] section
    with empty Added, Changed and Fixed headings.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

UNRELEASED = "## [Unreleased]"
UNRELEASED_TEMPLATE = [UNRELEASED, "", "### Added", "", "### Changed", "", "### Fixed", ""]


def _trim_blank_lines(lines: list[str]) -> list[str]:
    """The lines without leading and trailing blank lines."""
    start = next((i for i, line in enumerate(lines) if line.strip()), len(lines))
    end = len(lines) - next((i for i, line in enumerate(reversed(lines)) if line.strip()), len(lines))
    return lines[start:end]


def _blocks(lines: list[str]) -> list[list[str]]:
    """Split a section body into blocks, each starting at a "###" heading (the first block
    holds any text before the first heading)."""
    blocks: list[list[str]] = [[]]
    for line in lines:
        if line.startswith("### "):
            blocks.append([])
        blocks[-1].append(line)
    return blocks


def _block_lines(block: list[str]) -> list[str]:
    """A block as its heading (if any), a blank line, and its content; or no lines when it
    has no content."""
    has_heading = bool(block) and block[0].startswith("### ")
    content = _trim_blank_lines(block[1:] if has_heading else block)
    if not content:
        return []
    heading = [block[0], ""] if has_heading else []
    return [*heading, *content, ""]


def _without_empty_headings(lines: list[str]) -> list[str]:
    """The section body without "###" headings that have no entries, blank-line separated."""
    return [line for block in _blocks(lines) for line in _block_lines(block)]


def _unreleased_span(lines: list[str]) -> tuple[int, int]:
    """The line range of the [Unreleased] section body: after its heading, up to the next
    "## " heading."""
    if UNRELEASED not in lines:
        errmsg = f"no {UNRELEASED} section"
        raise ValueError(errmsg)
    start = lines.index(UNRELEASED) + 1
    end = next((i for i in range(start, len(lines)) if lines[i].startswith("## ")), len(lines))
    return start, end


def prepare_changelog(text: str, version: str, date: str) -> str:
    """The changelog with the [Unreleased] entries released as VERSION on DATE."""
    lines = text.splitlines()
    if any(line.startswith(f"## [{version}]") for line in lines):
        errmsg = f"there is already a [{version}] section"
        raise ValueError(errmsg)
    start, end = _unreleased_span(lines)
    released = _without_empty_headings(lines[start:end])
    if not released:
        errmsg = f"the {UNRELEASED} section has no entries"
        raise ValueError(errmsg)
    head = lines[: start - 1]
    new_lines = [*head, *UNRELEASED_TEMPLATE, f"## [{version}] - {date}", "", *released, *lines[end:]]
    return "\n".join(new_lines) + "\n"


def cmd_prepare_changelog(args: argparse.Namespace) -> int:
    """Rewrite the changelog file for the release."""
    path = Path(args.changelog)
    try:
        path.write_text(prepare_changelog(path.read_text(encoding="utf-8"), args.version, args.date), encoding="utf-8")
    except (OSError, ValueError) as ex:
        sys.stderr.write(f"❌ Error: {path}: {ex}\n")
        return 1
    return 0


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    prepare = sub.add_parser("prepare-changelog")
    prepare.add_argument("version")
    prepare.add_argument("date")
    prepare.add_argument("--changelog", default="CHANGELOG.md")
    prepare.set_defaults(handler=cmd_prepare_changelog)
    args = parser.parse_args(argv)
    return int(args.handler(args))


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
