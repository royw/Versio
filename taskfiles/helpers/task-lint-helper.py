#!/usr/bin/env python3

# SPDX-FileCopyrightText: 2024 Roy Wright
# SPDX-FileCopyrightText: 2026 Roy Wright
#
# SPDX-License-Identifier: MIT

"""Task helper utilities used by go-task Taskfiles.

This module provides a small CLI that consolidates linting checks which are
awkward to express in YAML (or need to be cross-platform).

Subcommands:
- check-tmp-paths <path>
  - Searches Python files under <path> for hardcoded '"/tmp/' occurrences.
  - Exits non-zero when any matches are found.
- check-init-py <path>
  - Ensures __init__.py files under <path> contain only docstrings (no code).
  - Exits non-zero on violations.
- check-emojis <path>
  - Searches for emojis in files matching <path>.
  - Exits non-zero when any matches are found.
- fix-emojis <path>
  - Replaces emoji characters in files matching <path> using EMOJI_REPLACEMENTS_MAP.
- executable-exists <path>
  - Checks if the given executable name exists on PATH.
  - Exits zero when found, non-zero otherwise.

Environment:
- EMOJI_REPLACEMENTS_MAP
  - Space-separated "emoji:replacement" pairs.
"""

from __future__ import annotations

import argparse
import ast
import os
import shutil
import subprocess
import sys
from collections import Counter
from collections.abc import Iterable
from pathlib import Path


def _has_glob_chars(value: str) -> bool:
    """Return True if the string contains glob metacharacters."""
    return any(ch in value for ch in "*?[")


def _iter_paths_from_spec(path_spec: str) -> Iterable[Path]:
    """Yield paths matching a path spec.

    The spec may be a literal path or a glob (e.g. 'src/**/*.py').
    """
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
    """Yield files matching `path_spec`.

    If the spec resolves to a directory, yields all files under it.
    """
    for p in _iter_paths_from_spec(path_spec):
        yield from _files_of_path(p)


def _read_text_lenient(path: Path) -> str | None:
    """Read a file as UTF-8 ignoring decode errors; return None on OSError."""
    try:
        return path.read_text(encoding="utf-8", errors="ignore")
    except OSError:
        return None


def _out(line: str) -> None:
    """Write a single line to stdout."""
    sys.stdout.write(line + "\n")


def _err(line: str) -> None:
    """Write a single line to stderr."""
    sys.stderr.write(line + "\n")


def _replace_emojis_in_file(path: Path, replacements: dict[str, str]) -> bool:
    """Replace emojis in a single file.

    Returns True if the file was modified.
    """
    try:
        content = path.read_text(encoding="utf-8")
    except OSError:
        return False

    updated = content
    for emoji, replacement in replacements.items():
        updated = updated.replace(emoji, replacement)

    if updated == content:
        return False

    path.write_text(updated, encoding="utf-8")
    return True


def _line_has_any(line: str, needles: list[str]) -> bool:
    """Return True if any of `needles` occurs in `line`."""
    return any(n in line for n in needles)


def _emoji_lines_in_file(path: Path, emojis: list[str]) -> list[tuple[int, str]]:
    """Return (lineno, line) pairs for lines of `path` containing any of `emojis`."""
    if not path.is_file():
        return []
    text = _read_text_lenient(path)
    if text is None:
        return []
    return [(i, line) for i, line in enumerate(text.splitlines(), start=1) if _line_has_any(line, emojis)]


def _search_emojis_in_files(emojis: list[str], files: Iterable[Path]) -> bool:
    """Search for any of `emojis` in `files`.

    Prints matching lines to stdout. Returns True if any match is found.
    """
    found = False
    for path in files:
        for i, line in _emoji_lines_in_file(path, emojis):
            _out(f"{path}:{i}:{line}")
            found = True
    return found


def _find_needle_in_text(text: str, needle: str) -> list[tuple[int, str]]:
    """Return (lineno, line) pairs for every line containing needle."""
    return [(i, line) for i, line in enumerate(text.splitlines(), start=1) if needle in line]


def _find_needle_in_py_file(f: Path, needle: str) -> list[tuple[int, str]]:
    """Return (lineno, line) pairs for needle in `f` if it is a readable .py file."""
    if f.suffix != ".py":
        return []
    text = _read_text_lenient(f)
    if text is None:
        return []
    return _find_needle_in_text(text, needle)


def _find_needle_in_py_files(path: str, needle: str) -> list[tuple[Path, int, str]]:
    """Return (file, lineno, line) tuples for every occurrence of needle in .py files."""
    matches: list[tuple[Path, int, str]] = []
    for f in _iter_files_from_spec(path):
        matches.extend((f, lineno, line) for lineno, line in _find_needle_in_py_file(f, needle))
    return matches


def cmd_check_tmp_paths(path: str) -> int:
    """Implementation for `check-tmp-paths` subcommand.

    Verifies that no Python files contain hardcoded '/tmp/' paths.
    """
    _out("Checking for hardcoded /tmp/ paths...")
    matches = _find_needle_in_py_files(path, '"/tmp/')

    if not matches:
        _out("PASS No hardcoded /tmp/ paths found")
        return 0

    for f, i, line in matches:
        _out(f"{f}:{i}:{line}")

    _out("FAIL Hardcoded /tmp/ paths found - use tmp_path fixture instead")
    _out(f"FAIL Lint failed - {len(matches)} hardcoded /tmp/ paths found")
    _out("Fix: Replace hardcoded /tmp/ paths with pytest's tmp_path fixture")
    return 1


def _init_py_has_code(tree: ast.AST) -> bool:
    """Return True if the AST contains anything beyond docstrings."""
    for node in getattr(tree, "body", []):
        if isinstance(node, ast.Expr) and isinstance(getattr(node, "value", None), ast.Constant):
            continue
        return True
    return False


_INIT_PY_VIOLATION_COMMENT = "# NOTE: Project standard violation - no code in __init__.py files"


def _read_init_py(f: Path) -> str | None:
    """Return the content of a non-empty __init__.py, or None if empty or unreadable."""
    try:
        if f.stat().st_size == 0:
            return None
        return f.read_text(encoding="utf-8")
    except OSError:
        return None


def _report_init_py_code(f: Path, has_documented_violation: bool) -> None:
    """Report an __init__.py file that contains code."""
    if has_documented_violation:
        _out(f"WARN: {f} contains documented code violation")
    else:
        _err(f"FAIL: {f} contains undocumented code beyond docstrings")


def _check_single_init_py(f: Path) -> tuple[bool, bool]:
    """Return (is_clean, has_documented_violation) for the __init__.py file.

    Args:
        f: Path to the __init__.py file

    Returns:
        tuple: (is_clean, has_documented_violation)
            - is_clean: True if file is empty or docstring-only
            - has_documented_violation: True if file contains the documented violation comment
    """
    content = _read_init_py(f)
    if content is None:
        return True, False

    # Check for documented violation comment
    has_documented_violation = _INIT_PY_VIOLATION_COMMENT in content

    try:
        tree = ast.parse(content)
    except SyntaxError as e:
        _err(f"ERROR: {f} has syntax error: {e}")
        return False, has_documented_violation

    if not _init_py_has_code(tree):
        return True, has_documented_violation
    _report_init_py_code(f, has_documented_violation)
    return False, has_documented_violation


def _classify_init_py(f: Path) -> str:
    """Classify an __init__.py file as "clean", "warning" or "error"."""
    is_clean, has_documented_violation = _check_single_init_py(f)
    if is_clean:
        return "clean"
    return "warning" if has_documented_violation else "error"


def _count_init_py_violations(path: str) -> tuple[int, int]:
    """Count errors and warnings in __init__.py files.

    Returns:
        tuple: (errors, warnings)
    """
    counts = Counter(_classify_init_py(f) for f in _iter_files_from_spec(path) if f.name == "__init__.py")
    return counts["error"], counts["warning"]


def _report_init_py_summary(errors: int, warnings: int) -> None:
    """Print the summary lines for __init__.py violations."""
    if errors > 0:
        _out(f"FAIL Found {errors} __init__.py file(s) with undocumented code violations")

    if warnings > 0:
        _out(f"WARN Found {warnings} __init__.py file(s) with documented code violations")


def cmd_check_init_py_clean(path: str) -> int:
    """Implementation for `check-init-py` subcommand."""
    _out("Checking __init__.py files for code violations...")

    errors, warnings = _count_init_py_violations(path)

    # Both counts are non-negative, so a zero sum means no violations at all
    if errors + warnings == 0:
        _out("PASS All __init__.py files are clean (docstrings only)")
        return 0

    _report_init_py_summary(errors, warnings)

    # Return non-zero only for errors, not warnings
    return 1 if errors > 0 else 0


def _parse_emoji_map(env_value: str) -> dict[str, str]:
    """Parse the EMOJI_REPLACEMENTS_MAP env var into a dict."""
    replacements: dict[str, str] = {}
    for pair in (env_value or "").split():
        if ":" not in pair:
            continue
        emoji, replacement = pair.split(":", 1)
        replacements[emoji] = replacement
    return replacements


def cmd_fix_emojis(path: str) -> int:
    """Implementation for `fix-emojis` subcommand."""
    emoji_map_value = os.environ.get("EMOJI_REPLACEMENTS_MAP", "")
    replacements = _parse_emoji_map(emoji_map_value)

    if not replacements:
        _out("No EMOJI_REPLACEMENTS_MAP provided; nothing to do")
        return 0

    for p in _iter_files_from_spec(path):
        if _replace_emojis_in_file(p, replacements):
            _out(f"  - Emojis removed from {p}")

    return 0


def _configured_emojis() -> list[str]:
    """Return the emojis (map keys) configured in EMOJI_REPLACEMENTS_MAP."""
    emoji_map_value = os.environ.get("EMOJI_REPLACEMENTS_MAP", "")
    replacements = _parse_emoji_map(emoji_map_value)
    return [e for e in replacements if e]


def cmd_check_emojis(path: str) -> int:
    """Implementation for `check-emojis` subcommand.

    Uses EMOJI_REPLACEMENTS_MAP to determine which emojis to search for (the map
    keys). Exits non-zero if any of the configured emojis are found.
    """
    emojis = _configured_emojis()
    if not emojis:
        return 0

    if not _search_emojis_in_files(emojis, _iter_files_from_spec(path)):
        return 0

    _out(f"FAIL Emojis found in {path}")
    _out("FAIL Emoji check failed - emojis found in codebase")
    return 1


def cmd_executable_exists(path: str) -> int:
    """Implementation for `executable-exists` subcommand.

    This is intended as a cross-platform replacement for Unix `command -v`.

    Returns:
    - 0 if the executable exists on PATH
    - 1 otherwise
    """
    return 0 if shutil.which(path) is not None else 1


def cmd_ensure_uv_tool(path: str) -> int:
    """Implementation for `ensure-uv-tool` subcommand.

    Ensures the given tool exists on PATH. If missing, attempts to install it
    with `uv tool install <tool>`.
    """
    if shutil.which(path) is not None:
        return 0

    proc = subprocess.run(
        ["uv", "tool", "install", path],
        check=False,
    )
    return proc.returncode


def cmd_run_pylint(path: str) -> int:
    """Implementation for `run-pylint` subcommand.

    Runs pylint via `uv run pylint`, applying pytest-friendly settings when
    linting tests.
    """
    argv = ["uv", "run", "pylint"]
    if path == "tests/":
        argv.append("--disable=redefined-outer-name")
    argv.append(path)
    proc = subprocess.run(argv, check=False)
    return proc.returncode


def main(argv: list[str]) -> int:
    """CLI entrypoint.

    Returns a process exit code.
    """
    parser = argparse.ArgumentParser(prog="task-lint-helper.py")
    sub = parser.add_subparsers(dest="command", required=True)

    dispatch = {
        "check-tmp-paths": cmd_check_tmp_paths,
        "check-init-py": cmd_check_init_py_clean,
        "check-emojis": cmd_check_emojis,
        "fix-emojis": cmd_fix_emojis,
        "executable-exists": cmd_executable_exists,
        "ensure-uv-tool": cmd_ensure_uv_tool,
        "run-pylint": cmd_run_pylint,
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
