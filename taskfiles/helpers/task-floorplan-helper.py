#!/usr/bin/env python3

# SPDX-FileCopyrightText: 2026 Roy Wright
#
# SPDX-License-Identifier: MIT
"""Floorplan helpers for go-task Taskfiles.

skill-dir
    Print the directory of the installed floorplan Claude Code plugin's skill (the one holding
    its scripts/), or nothing when the plugin is not installed. Always exits 0, so a Taskfile
    variable built from it never fails; the floorplan tasks check for an empty result instead.
"""

from __future__ import annotations

import json
import os
import sys
from collections.abc import Mapping
from pathlib import Path
from typing import Any

PLUGIN_KEY = "floorplan@floorplan"


def _claude_dir() -> Path:
    """Claude Code's configuration directory."""
    return Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude")


def _installed_plugins() -> Mapping[str, Any]:
    """Claude Code's record of installed plugins, or an empty mapping if it cannot be read."""
    path = _claude_dir() / "plugins" / "installed_plugins.json"
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    plugins = data.get("plugins", data) if isinstance(data, dict) else {}
    return plugins if isinstance(plugins, dict) else {}


def _install_skill_dir(install: object) -> Path | None:
    """One install's skill directory, or None if the record has no install path."""
    if not isinstance(install, dict) or "installPath" not in install:
        return None
    return Path(install["installPath"]) / "skills" / "floorplan"


def _skill_dirs(installs: list[Any]) -> list[Path]:
    """The skill directories of the plugin's installs that exist on disk."""
    dirs = [_install_skill_dir(install) for install in installs]
    return [path for path in dirs if path and (path / "scripts").is_dir()]


def skill_dir() -> Path | None:
    """The installed floorplan skill's directory, or None when the plugin is not installed."""
    installs = _installed_plugins().get(PLUGIN_KEY)
    dirs = _skill_dirs(installs) if isinstance(installs, list) else []
    return dirs[-1] if dirs else None


def main(argv: list[str]) -> int:
    if argv != ["skill-dir"]:
        sys.stderr.write(f"usage: {Path(__file__).name} skill-dir\n")
        return 2
    found = skill_dir()
    sys.stdout.write(str(found) if found else "")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
