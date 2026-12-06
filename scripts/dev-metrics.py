#!/usr/bin/env python3

# SPDX-FileCopyrightText: 2024 Roy Wright
# SPDX-FileCopyrightText: 2026 Roy Wright
#
# SPDX-License-Identifier: MIT

"""Project Metrics Summary Script.

Provides a concise overview of project statistics including:
- Source code metrics (files, SLOC, complexity)
- Test code metrics (coverage, test counts)
- Code quality metrics (duplication, risk analysis)

Architecture:
1. Data gathering phase - collect all metrics into data structures
2. Report generation phase - format and display results
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
import tomllib
from argparse import Namespace
from collections import defaultdict
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from textwrap import dedent
from typing import Any

from custom_argparse import CustomArgumentParser as ArgumentParser


# ANSI color codes
class Colors:
    """ANSI color codes for terminal output."""

    BOLD = "\033[1m"
    CYAN = "\033[0;36m"
    GREEN = "\033[0;32m"
    YELLOW = "\033[0;33m"
    RED = "\033[0;31m"
    NC = "\033[0m"  # No Color


@dataclass
class MetricsConfig:
    """Configuration for metrics script."""

    src_paths: list[Path] = field(default_factory=list)  # [Path("src")]
    tests_paths: list[Path] = field(default_factory=list)  # [Path("tests")]
    radon_list: list[str] = field(default_factory=list)  # ["radon"]
    pylint_list: list[str] = field(default_factory=list)  # ["pylint"]
    pytest_list: list[str] = field(default_factory=list)  # ["pytest"]
    test_pattern: str = "test_*.py"
    test_types: list[str] = field(default_factory=list)  # List of subdirectory filters (e.g., "unit", "functional")
    package: str = ""  # Top-level package name (auto-detected if empty)
    excluded_files: list[str] = field(default_factory=list)  # List of files to exclude from untested files report


@dataclass
class SourceMetrics:
    """Source code metrics."""

    total_files: int = 0
    max_lines: int = 0
    avg_lines: int = 0
    total_sloc: int = 0
    avg_code_paths: float = 0.0
    max_code_paths: int = 0
    duplication_score: str = "N/A"
    top_imports: list[tuple[str, int]] = field(default_factory=list)
    complexity_exclusions: list[str] = field(default_factory=list)


@dataclass
class TestMetrics:
    """Test code metrics."""

    total_test_files: int = 0
    total_sloc: int = 0
    unit_tests: int = 0
    functional_tests: int = 0
    integration_tests: int = 0
    e2e_tests: int = 0
    regression_tests: int = 0
    untested_files: list[tuple[str, int]] = field(default_factory=list)


@dataclass
class ComplexityMetrics:
    """Complexity metrics."""

    top5_complex: list[tuple[str, int]] = field(default_factory=list)
    total_paths: int = 0
    avg_paths: float = 0.0
    max_paths: int = 0
    files_high_cc: int = 0
    all_complexities: dict[str, int] = field(default_factory=dict)


@dataclass
class CoverageMetrics:
    """Coverage metrics."""

    overall_coverage: str = "N/A"
    coverage_distribution: dict[str, int] = field(default_factory=dict)
    coverage_sloc_distribution: dict[str, int] = field(default_factory=dict)
    test_results: str = ""


@dataclass
class RiskMetrics:
    """Risk analysis metrics."""

    high_risk_files: list[tuple[str, int, float, float, int]] = field(default_factory=list)


@dataclass
class ProjectMetrics:
    """Complete project metrics."""

    source: SourceMetrics = field(default_factory=SourceMetrics)
    tests: TestMetrics = field(default_factory=TestMetrics)
    complexity: ComplexityMetrics = field(default_factory=ComplexityMetrics)
    coverage: CoverageMetrics = field(default_factory=CoverageMetrics)
    risk: RiskMetrics = field(default_factory=RiskMetrics)


def output(message: str) -> None:
    print(message)  # noqa: T201


def error(message: str, exception: Exception | None = None) -> None:
    print(f"{Colors.RED}{message}{Colors.NC}")  # noqa: T201
    if exception:
        print(f"{Colors.RED}{exception}{Colors.NC}")  # noqa: T201


def run_command(cmd: list[str], message: str = "") -> subprocess.CompletedProcess[str]:
    """Run a shell command and return the result."""
    if message:
        output(f"{Colors.CYAN}{message}{Colors.NC}")
    else:
        output(f"Running: {' '.join(cmd)}...")
    return subprocess.run(cmd, capture_output=True, text=True, check=False)  # noqa: S603


# ============================================================================
# METRICS GATHERING
# ============================================================================


def detect_package_name(src_paths: list[Path]) -> str:
    """Auto-detect package name from src directory or pyproject.toml.

    Strategy:
    1. If exactly one package directory (containing __init__.py) exists in src_path, use it
    2. Otherwise, use snake_case of project.name from pyproject.toml
    3. Fallback to "appimage_updater"
    """
    # Look for package directories (containing __init__.py) in src_path
    packages = [name for src_path in src_paths for name in _package_names_in(src_path)]

    # If exactly one package, use it
    if len(packages) == 1:
        return packages[0]

    # Otherwise, use snake_case of project name from pyproject.toml
    return _project_name_from_pyproject()


def _is_package_dir(path: Path) -> bool:
    """Return True if path is a directory containing __init__.py."""
    return path.is_dir() and (path / "__init__.py").exists()


def _package_names_in(src_path: Path) -> list[str]:
    """Return the names of package directories directly under src_path."""
    if not src_path.exists():
        return []
    return [d.name for d in src_path.iterdir() if _is_package_dir(d)]


def _project_name_from_pyproject() -> str:
    """Return snake_case of project.name from pyproject.toml, or a fallback."""
    try:
        with open("pyproject.toml", "rb") as f:
            data = tomllib.load(f)
            project_name: str = data.get("project", {}).get("name", "")
            # Convert to snake_case
            return project_name.replace("-", "_")
    except Exception as ex:
        error("unable to detect project name from pyproject.toml", ex)
    return "unknown_project"  # fallback


def load_complexity_exclusions() -> list[str]:
    """Load complexity exclusion list from pyproject.toml."""
    try:
        with open("pyproject.toml", "rb") as f:
            data = tomllib.load(f)
        project_name = data.get("project", {}).get("name")
        if not project_name:
            return []
        exclusions = data.get("tool", {}).get(project_name, {}).get("complexity", {}).get("exclude", [])
        # Ensure we return a list of strings
        if isinstance(exclusions, list):
            return [str(item) for item in exclusions]
        return []
    except Exception:
        return []


def _path_list_to_str_parts(path_list: list[Path]) -> list[str]:
    return [str(p) for p in path_list]


def _path_list_to_str(path_list: list[Path]) -> str:
    return " ".join(_path_list_to_str_parts(path_list))


def gather_complexity_metrics(config: MetricsConfig) -> ComplexityMetrics:
    """Gather complexity metrics using radon."""
    metrics = ComplexityMetrics()

    try:
        result = run_command(config.radon_list + ["cc", *_path_list_to_str_parts(config.src_paths), "-a", "-j"])
        if result.returncode != 0:
            return metrics

        _populate_complexity_metrics(metrics, json.loads(result.stdout))

    except Exception as e:
        output(f"{Colors.YELLOW}Error calculating complexity: {e}{Colors.NC}")

    return metrics


def _file_complexity_stats(data: dict[str, Any]) -> tuple[list[tuple[str, int]], list[int]]:
    """Return per-file (path, max complexity) pairs and per-file total code paths."""
    file_complexities: list[tuple[str, int]] = []
    file_code_paths: list[int] = []
    for filepath, blocks in data.items():
        if not blocks:
            continue
        complexities = [block.get("complexity", 0) for block in blocks]
        file_complexities.append((filepath, max(complexities)))
        file_code_paths.append(sum(complexities))
    return file_complexities, file_code_paths


def _populate_complexity_metrics(metrics: ComplexityMetrics, data: dict[str, Any]) -> None:
    """Fill complexity metrics from radon cc JSON data."""
    file_complexities, file_code_paths = _file_complexity_stats(data)
    file_complexities.sort(key=lambda x: x[1], reverse=True)
    total_code_paths = sum(file_code_paths)

    avg_paths_per_file = total_code_paths / len(file_code_paths) if file_code_paths else 0
    max_paths_in_file = max(file_code_paths) if file_code_paths else 0

    # Count files with complexity > 5 (grade B or worse)
    # Radon grades: A=1-5, B=6-10, C=11-20, D=21-50, E=51-100, F=100+
    files_high_cc = sum(1 for _, complexity in file_complexities if complexity > 5)

    metrics.top5_complex = file_complexities[:5]
    metrics.total_paths = total_code_paths
    metrics.avg_paths = avg_paths_per_file
    metrics.max_paths = max_paths_in_file
    metrics.files_high_cc = files_high_cc
    metrics.all_complexities = dict(file_complexities)


def gather_source_metrics(complexity: ComplexityMetrics, config: MetricsConfig) -> SourceMetrics:
    """Gather source code metrics."""
    metrics = SourceMetrics()

    # Load complexity exclusions
    metrics.complexity_exclusions = load_complexity_exclusions()

    py_files = [f for src_path in config.src_paths for f in src_path.rglob("*.py")]
    metrics.total_files = len(py_files)

    # Lines per file statistics
    line_counts = [len(f.read_text().splitlines()) for f in py_files]
    metrics.max_lines, metrics.avg_lines = _line_count_stats(line_counts)

    # SLOC calculation
    metrics.total_sloc = _total_sloc_of_files(py_files)

    # Code paths from complexity
    metrics.avg_code_paths = complexity.avg_paths
    metrics.max_code_paths = complexity.max_paths

    # Duplication score
    metrics.duplication_score = _duplication_score(config, metrics.duplication_score)

    # Top imports
    metrics.top_imports = _top_imports(py_files)

    return metrics


def _line_count_stats(line_counts: list[int]) -> tuple[int, int]:
    """Return (max, integer average) of line counts, or zeros if empty."""
    if not line_counts:
        return 0, 0
    return max(line_counts), sum(line_counts) // len(line_counts)


def _count_sloc_lines(lines: list[str]) -> int:
    """Count non-blank lines that are not comments."""
    return sum(1 for line in lines if line.strip() and not line.strip().startswith("#"))


def _total_sloc_of_files(files: list[Path]) -> int:
    """Sum simple SLOC counts over files."""
    return sum(_count_sloc_lines(f.read_text().splitlines()) for f in files)


def _duplication_score(config: MetricsConfig, default: str) -> str:
    """Return pylint duplicate-code score, or default if unavailable."""
    marker = "Your code has been rated at"
    # noinspection PyBroadException
    try:
        result = run_command(
            config.pylint_list
            + ["--disable=all", "--enable=duplicate-code", *_path_list_to_str_parts(config.src_paths)]
        )
        for line in result.stdout.split("\n"):
            if marker in line:
                return line.split(marker)[1].split("/")[0].strip() + "/10"
    except Exception as e:
        # Duplication score is optional, continue without it
        output(f"{Colors.YELLOW}Could not calculate duplication score: {e}{Colors.NC}")
    return default


def _count_import_lines(content: str) -> int:
    """Count lines starting with an import statement."""
    return sum(1 for line in content.splitlines() if line.startswith(("import ", "from ")))


def _top_imports(py_files: list[Path]) -> list[tuple[str, int]]:
    """Return the five files with the most import lines."""
    import_counts = [(str(f), _count_import_lines(f.read_text())) for f in py_files]
    import_counts.sort(key=lambda x: x[1], reverse=True)
    return import_counts[:5]


def _find_test_files(config: MetricsConfig) -> list[Path]:
    """Return the test files to measure.

    Without test types, every tests path is searched recursively.  With test types, only
    the selected test type directories are searched recursively, plus the test files directly
    under each base tests path (the flat layout, which test counting treats as unit tests).
    """
    if not config.test_types:
        return _rglob_dirs(config.tests_paths, config.test_pattern)
    type_dirs = _filter_test_paths_by_types(config.tests_paths, config.test_types)
    return _rglob_dirs(type_dirs, config.test_pattern) + _flat_test_files(config)


def _rglob_dirs(dirs: list[Path], pattern: str) -> list[Path]:
    """Recursively glob each distinct existing directory, in sorted order."""
    existing = sorted({d for d in dirs if d.exists()})
    return [f for d in existing for f in d.rglob(pattern)]


def _flat_test_files(config: MetricsConfig) -> list[Path]:
    """Test files directly under base tests paths (paths that are not themselves a test type dir)."""
    bases = sorted({p for p in config.tests_paths if p.name not in config.test_types})
    return [f for base in bases for f in base.glob(config.test_pattern)]


def gather_test_metrics(config: MetricsConfig, sloc_map: dict[str, int] | None = None) -> TestMetrics:
    """Gather test code metrics."""
    metrics = TestMetrics()

    tests_files = _find_test_files(config)

    metrics.total_test_files = len(tests_files)

    # Test SLOC
    metrics.total_sloc = _total_sloc_of_files(tests_files)

    # Count test functions by type
    _count_test_functions_by_type(metrics, config)

    # Find untested files
    _find_untested_files(metrics, config, sloc_map)

    return metrics


def _get_base_test_path(config: MetricsConfig) -> Path:
    """Get the base test directory path."""
    base_test_path = config.tests_paths[0]
    if base_test_path.parent.name == "tests" or base_test_path.name != "tests":
        # We have specific subdirectories, use parent
        base_test_path = base_test_path.parent if base_test_path.parent.name == "tests" else Path("tests")
    return base_test_path


def _generate_test_type_mapping(config: MetricsConfig, base_test_path: Path) -> list[tuple[str, str]]:
    """Generate test type mapping from test paths or subdirectories."""
    # If we have multiple specific test paths, use them
    if _has_specific_test_paths(config):
        test_type_mapping = [(test_path.name, f"{test_path.name}_tests") for test_path in config.tests_paths]
    # Otherwise, discover from base directory
    else:
        test_type_mapping = _discover_test_types(base_test_path)

    # Fallback to common test types if no subdirectories found
    if not test_type_mapping:
        test_type_mapping = [
            ("unit", "unit_tests"),
            ("functional", "functional_tests"),
            ("integration", "integration_tests"),
            ("e2e", "e2e_tests"),
            ("regression", "regression_tests"),
        ]

    return test_type_mapping


def _has_specific_test_paths(config: MetricsConfig) -> bool:
    """Return True if tests paths name specific test type directories."""
    paths = config.tests_paths
    return len(paths) > 1 or (len(paths) == 1 and paths[0].name in config.test_types)


def _is_test_type_dir(path: Path) -> bool:
    """Return True if path is a non-private, non-hidden directory."""
    return path.is_dir() and not path.name.startswith(("_", "."))


def _discover_test_types(base_test_path: Path) -> list[tuple[str, str]]:
    """Discover test types from subdirectories of the base test directory."""
    if not base_test_path.exists():
        return []
    return [(subdir.name, f"{subdir.name}_tests") for subdir in base_test_path.iterdir() if _is_test_type_dir(subdir)]


def _get_test_function_pattern(config: MetricsConfig) -> str:
    """Extract function pattern from test_pattern (e.g., 'test_*.py' -> 'def test_')."""
    func_prefix = config.test_pattern.split("_")[0] if "_" in config.test_pattern else "test"
    return f"def {func_prefix}_"


def _count_test_functions_in_dir(test_dir: Path, test_pattern: str, func_pattern: str) -> int:
    """Count test functions in a directory."""
    return sum(_count_test_function_lines(f.read_text(), func_pattern) for f in test_dir.rglob(test_pattern))


def _count_test_function_lines(content: str, func_pattern: str) -> int:
    """Count lines that start (after indentation) with the test function pattern."""
    return sum(1 for line in content.splitlines() if line.strip().startswith(func_pattern))


def _count_test_functions_by_type(metrics: TestMetrics, config: MetricsConfig) -> None:
    """Count test functions by test type."""
    if not config.tests_paths:
        return

    base_test_path = _get_base_test_path(config)
    test_type_mapping = _generate_test_type_mapping(config, base_test_path)
    func_pattern = _get_test_function_pattern(config)

    # Filter test types based on config.test_types if specified
    filtered_test_paths = _filter_test_paths_by_types(config.tests_paths, config.test_types)
    filtered_test_type_names = {path.name for path in filtered_test_paths}

    for test_type, attr_name in test_type_mapping:
        # Only count if this test type is in the filtered list (or no filter applied)
        if _is_selected_test_type(test_type, config.test_types, filtered_test_type_names):
            _set_test_type_count(metrics, attr_name, base_test_path / test_type, config.test_pattern, func_pattern)

    metrics.unit_tests += _count_requested_flat_layout_tests(config, base_test_path, func_pattern)


def _is_selected_test_type(test_type: str, test_types: list[str], filtered_names: set[str]) -> bool:
    """Return True if no test type filter is applied or test_type passes it."""
    return not test_types or test_type in filtered_names


def _set_test_type_count(
    metrics: TestMetrics, attr_name: str, test_dir: Path, test_pattern: str, func_pattern: str
) -> None:
    """Set the test count attribute for a test type directory, if it exists."""
    if test_dir.exists():
        count = _count_test_functions_in_dir(test_dir, test_pattern, func_pattern)
        setattr(metrics, attr_name, count)


def _count_requested_flat_layout_tests(config: MetricsConfig, base_test_path: Path, func_pattern: str) -> int:
    """Flat layout fallback: test functions in files directly under the base directory count
    as unit tests, but only when that directory is one of the requested tests paths."""
    if base_test_path not in config.tests_paths:
        return 0
    return _count_flat_layout_tests(base_test_path, config.test_pattern, func_pattern)


def _count_flat_layout_tests(base_test_path: Path, test_pattern: str, func_pattern: str) -> int:
    """Count test functions in test files directly under the base directory."""
    if not base_test_path.exists():
        return 0
    return sum(_count_test_function_lines(f.read_text(), func_pattern) for f in base_test_path.glob(test_pattern))


def _collect_source_files_with_sloc(config: MetricsConfig, sloc_map: dict[str, int] | None = None) -> dict[str, int]:
    """Collect source files with their SLOC counts (only files with SLOC > 20)."""
    src_files_with_sloc: dict[str, int] = {}
    for src_path in config.src_paths:
        src_files_with_sloc.update(_source_files_with_sloc_in(src_path, sloc_map))
    return src_files_with_sloc


def _source_files_with_sloc_in(src_path: Path, sloc_map: dict[str, int] | None) -> dict[str, int]:
    """Collect source files under one path with SLOC > 20."""
    found: dict[str, int] = {}
    for src_file in src_path.rglob("*.py"):
        if "__pycache__" in str(src_file):
            continue
        # Use radon SLOC if available, otherwise fall back to simple counting
        sloc = _calculate_file_sloc(str(src_file), sloc_map)
        if sloc > 20:
            found[str(Path(*src_file.parts[1:]))] = sloc
    return found


def _extract_tested_modules(config: MetricsConfig) -> set[str]:
    """Extract module paths that are imported in test files."""
    tested_modules: set[str] = set()
    for tests_path in config.tests_paths:
        tested_modules.update(_tested_modules_under(tests_path, config))
    return tested_modules


def _tested_modules_under(tests_path: Path, config: MetricsConfig) -> set[str]:
    """Extract module paths imported by test files under one tests path."""
    tested_modules: set[str] = set()
    if not tests_path.exists():
        return tested_modules
    for tests_file in tests_path.rglob(config.test_pattern):
        tested_modules.update(_modules_imported_in(tests_file.read_text(), config.package))
    return tested_modules


def _modules_imported_in(content: str, package: str) -> set[str]:
    """Return module file paths of package imported in content."""
    # Use config.package for import matching
    imports = re.findall(rf"from {package}\.(\S+) import", content)
    imports += re.findall(rf"import {package}\.(\S+)", content)
    return {f"{package}/{imp.replace('.', '/')}.py" for imp in imports}


def _filter_untested_files(
    src_files_with_sloc: dict[str, int], tested_modules: set[str], excluded_files: list[str]
) -> list[tuple[str, int]]:
    """Filter source files to find untested ones."""
    untested: list[tuple[str, int]] = []
    for source_file, sloc in src_files_with_sloc.items():
        normalized: str = str(source_file).replace("\\", "/")
        if normalized not in tested_modules and not any(x in normalized for x in excluded_files):
            untested.append((normalized, sloc))
    untested.sort(key=lambda x: x[1], reverse=True)
    return untested[:10]


def _find_untested_files(metrics: TestMetrics, config: MetricsConfig, sloc_map: dict[str, int] | None = None) -> None:
    """Find source files without corresponding tests."""
    src_files_with_sloc = _collect_source_files_with_sloc(config, sloc_map)
    tested_modules = _extract_tested_modules(config)
    metrics.untested_files = _filter_untested_files(src_files_with_sloc, tested_modules, config.excluded_files)


def _filter_test_paths_by_types(test_paths: list[Path], test_types: list[str]) -> list[Path]:
    """Build test paths by combining base paths with test type subdirectories.

    If test_types is empty, return all test_paths as-is.
    Otherwise, a test path that is itself a selected test type directory is kept as-is,
    and for every other test path each existing test type subdirectory is used.

    Example:
        test_paths = [Path("tests")]
        test_types = ["unit", "functional"]
        Returns: [Path("tests/unit"), Path("tests/functional")]

        test_paths = [Path("tests/unit")]
        test_types = ["unit"]
        Returns: [Path("tests/unit")]
    """
    if not test_types:
        return test_paths

    return [full_path for base_path in test_paths for full_path in _selected_test_type_dirs(base_path, test_types)]


def _selected_test_type_dirs(base_path: Path, test_types: list[str]) -> list[Path]:
    """The base path itself if it is a selected test type directory, otherwise its selected subdirectories."""
    if base_path.name in test_types:
        return [base_path] if _is_existing_dir(base_path) else []
    return _existing_test_type_dirs(base_path, test_types)


def _is_existing_dir(path: Path) -> bool:
    """Return True if path exists and is a directory."""
    return path.exists() and path.is_dir()


def _existing_test_type_dirs(base_path: Path, test_types: list[str]) -> list[Path]:
    """Combine base path with each test type subdirectory, keeping existing directories."""
    return [base_path / test_type for test_type in test_types if _is_existing_dir(base_path / test_type)]


def gather_coverage_metrics(config: MetricsConfig, sloc_map: dict[str, int] | None = None) -> CoverageMetrics:
    """Gather coverage metrics by running pytest."""
    metrics = CoverageMetrics()

    cov_list = [f"--cov={p}/{config.package}" for p in config.src_paths]

    # Filter test paths by test_types if specified
    test_paths = _filter_test_paths_by_types(config.tests_paths, config.test_types)

    result = run_command(
        [
            *config.pytest_list,
            "--timeout",
            "30",
            *_path_list_to_str_parts(test_paths),
            *cov_list,
            "--cov-report=json:coverage.json",
            "--cov-report=html:htmlcov",
            "--quiet",
            "--no-header",
            "--tb=no",
        ]
    )

    # Extract test results
    _extract_test_results(result, metrics)

    if not Path("coverage.json").exists():
        return metrics

    _parse_coverage_json(metrics, sloc_map)

    return metrics


def _extract_test_results(result: subprocess.CompletedProcess[str], metrics: CoverageMetrics) -> None:
    """Extract test results from pytest output."""
    for line in result.stdout.split("\n"):
        if "passed" in line or "failed" in line or "xfailed" in line:
            metrics.test_results = line.strip()
            break


def _parse_coverage_json(metrics: CoverageMetrics, sloc_map: dict[str, int] | None = None) -> None:
    """Parse coverage.json file for coverage metrics."""
    try:
        with open("coverage.json") as f:
            data = json.load(f)

        totals = data.get("totals", {})
        percent_covered = totals.get("percent_covered", 0)
        metrics.overall_coverage = f"{percent_covered:.1f}%"

        # Coverage distribution
        _calculate_coverage_distribution_from_json(data, metrics, sloc_map)

    except FileNotFoundError:
        output(f"{Colors.YELLOW}Error: coverage.json not found{Colors.NC}")
    except Exception as e:
        output(f"{Colors.YELLOW}Error parsing coverage: {e}{Colors.NC}")


def _calculate_coverage_distribution_from_json(
    data: dict[str, Any], metrics: CoverageMetrics, sloc_map: dict[str, int] | None = None
) -> None:
    """Calculate coverage distribution across files from JSON data."""
    ranges: dict[str, int] = defaultdict(int)
    sloc_ranges: dict[str, int] = defaultdict(int)
    files = data.get("files", {})
    for filepath, file_data in files.items():
        if "__pycache__" in filepath:
            continue

        summary = file_data.get("summary", {})
        percent_covered = summary.get("percent_covered", 0)
        coverage_pct = int(percent_covered)
        range_key = _get_coverage_range(coverage_pct)
        ranges[range_key] += 1

        # Add actual SLOC for this file to the range
        sloc = _calculate_file_sloc(filepath, sloc_map)
        sloc_ranges[range_key] += sloc

    metrics.coverage_distribution = dict(ranges)
    metrics.coverage_sloc_distribution = dict(sloc_ranges)


def _get_sloc_from_radon(config: MetricsConfig) -> dict[str, int]:
    """Get SLOC counts for all files using radon raw."""
    sloc_map = {}
    try:
        result = run_command([*config.radon_list, "raw", *_path_list_to_str_parts(config.src_paths), "--json"])
        if result.returncode == 0:
            data = json.loads(result.stdout)
            for filepath, metrics in data.items():
                # Normalize path for comparison
                normalized = filepath.replace("\\", "/")
                sloc_map[normalized] = metrics.get("sloc", 0)
    except Exception:
        pass
    return sloc_map


def _calculate_file_sloc(filepath: str, sloc_map: dict[str, int] | None = None) -> int:
    """Calculate actual SLOC for a file.

    If sloc_map is provided (from radon), use that. Otherwise fall back to simple counting.
    """
    if sloc_map:
        normalized = filepath.replace("\\", "/")
        return sloc_map.get(normalized, 0)

    # Fallback: simple counting (less accurate, includes docstrings)
    return _count_file_sloc(filepath)


def _count_file_sloc(filepath: str) -> int:
    """Count SLOC of a file by simple line inspection, or 0 if unreadable."""
    try:
        with open(filepath, encoding="utf-8") as f:
            lines = f.readlines()
        return _count_sloc_lines(lines)
    except Exception:
        return 0


def _get_coverage_range(coverage_pct: int) -> str:
    """Get coverage range bucket for a given percentage."""
    ranges = [
        (100, "100%"),
        (90, "90-99%"),
        (80, "80-89%"),
        (70, "70-79%"),
        (60, "60-69%"),
        (50, "50-59%"),
        (40, "40-49%"),
        (30, "30-39%"),
        (20, "20-29%"),
        (10, "10-19%"),
    ]
    for threshold, label in ranges:
        if coverage_pct >= threshold:
            return label
    return "0-9%"


def gather_risk_metrics(
    complexity: ComplexityMetrics, config: MetricsConfig, sloc_map: dict[str, int] | None = None
) -> RiskMetrics:
    """Gather risk analysis metrics."""
    metrics = RiskMetrics()

    if not Path("coverage.json").exists() or not complexity.all_complexities:
        return metrics

    try:
        with open("coverage.json") as f:
            data = json.load(f)

        # Build file coverage and SLOC map from JSON
        file_coverage, file_sloc = _build_coverage_and_sloc_maps(data, sloc_map)

        # Calculate risk scores
        ratios = [
            _risk_entry(_resolve_risk_path(filepath, config, file_coverage), comp, file_coverage, file_sloc)
            for filepath, comp in complexity.all_complexities.items()
        ]

        ratios.sort(key=lambda x: x[3], reverse=True)
        metrics.high_risk_files = ratios[:5]

    except Exception as e:
        output(f"{Colors.YELLOW}Error calculating risk: {e}{Colors.NC}")

    return metrics


def _build_coverage_and_sloc_maps(
    data: dict[str, Any], sloc_map: dict[str, int] | None
) -> tuple[dict[str, Any], dict[str, int]]:
    """Build normalized-path maps of coverage percent and SLOC from coverage JSON."""
    file_coverage: dict[str, Any] = {}
    file_sloc: dict[str, int] = {}
    files = data.get("files", {})
    for filepath, file_data in files.items():
        if "__pycache__" in filepath:
            continue
        summary = file_data.get("summary", {})
        percent_covered = summary.get("percent_covered", 0)
        # Calculate actual SLOC using radon data if available
        sloc = _calculate_file_sloc(filepath, sloc_map)
        # Normalize path for comparison
        normalized = filepath.replace("\\", "/")
        file_coverage[normalized] = percent_covered
        file_sloc[normalized] = sloc
    return file_coverage, file_sloc


def _resolve_risk_path(filepath: str, config: MetricsConfig, file_coverage: dict[str, Any]) -> str:
    """Normalize a complexity file path so it matches coverage paths."""
    normalized = filepath.replace("\\", "/")
    # Check if path starts with any of the src_paths
    if any(normalized.startswith(str(src_path)) for src_path in config.src_paths):
        return normalized
    # Try prepending each src_path with package name
    for src_path in config.src_paths:
        candidate = f"{src_path}/{config.package}/{normalized}"
        if candidate in file_coverage:
            return candidate
    return normalized


def _risk_entry(
    normalized: str, comp: int, file_coverage: dict[str, Any], file_sloc: dict[str, int]
) -> tuple[str, int, float, float, int]:
    """Build a (path, complexity, coverage, risk score, SLOC) tuple."""
    coverage = file_coverage.get(normalized, 0)
    sloc = file_sloc.get(normalized, 0)
    risk_score = comp * (100 - coverage) / 100
    return (normalized, comp, coverage, risk_score, sloc)


def gather_all_metrics(config: MetricsConfig) -> ProjectMetrics:
    """Gather all project metrics using configuration."""
    metrics = ProjectMetrics()

    # Get SLOC map from radon once for all functions to use
    sloc_map = _get_sloc_from_radon(config)

    # Order matters - complexity needed for other metrics
    metrics.complexity = gather_complexity_metrics(config)
    metrics.source = gather_source_metrics(metrics.complexity, config)
    metrics.tests = gather_test_metrics(config, sloc_map)
    metrics.coverage = gather_coverage_metrics(config, sloc_map)
    metrics.risk = gather_risk_metrics(metrics.complexity, config, sloc_map)

    return metrics


# ============================================================================
# REPORT GENERATION PHASE
# ============================================================================


def output_header(text: str) -> None:
    """output a colored header."""
    output(f"\n{Colors.BOLD}{Colors.GREEN}{text}{Colors.NC}")


def output_section_header(text: str) -> None:
    """output a colored section header."""
    output(f"\n{Colors.BOLD}{Colors.CYAN}{text}{Colors.NC}\n")


def report_source_metrics(metrics: SourceMetrics) -> None:
    """Display source code metrics."""
    output_header("Source Code (src/)")
    output(f"  Total files: {metrics.total_files}")
    output(f"  Maximum lines in a file: {metrics.max_lines}")
    output(f"  Average lines per file: {metrics.avg_lines}")
    output(f"  Total SLOC: {metrics.total_sloc}")
    output(f"  Average code paths per file: {metrics.avg_code_paths:.1f}")
    output(f"  Maximum code paths in a file: {metrics.max_code_paths}")
    output(f"  Code duplication score: {metrics.duplication_score}")
    output("  Top 5 files with most imports:")
    for filepath, count in metrics.top_imports:
        output(f"    {filepath:60s} ({count} imports)")


def report_complexity_exclusions(metrics: SourceMetrics) -> None:
    """Display complexity exclusions."""
    if not metrics.complexity_exclusions:
        return

    output_header("Functions Excluded from Complexity Checks")
    output(f"  Total excluded: {len(metrics.complexity_exclusions)}")
    output("  Excluded functions (legitimate domain complexity):")
    for func in metrics.complexity_exclusions:
        output(f"    - {func}")


def report_test_metrics(metrics: TestMetrics) -> None:
    """Display test code metrics."""
    output_header("Test Code (tests/)")
    output(f"  Total test files: {metrics.total_test_files}")
    output(f"  Total SLOC: {metrics.total_sloc}")
    output("  Test breakdown:")
    # Only show test types that have counts > 0
    for label, attr_name in _TEST_BREAKDOWN_LABELS:
        count = getattr(metrics, attr_name)
        if count > 0:
            output(f"    {label}: {count}")
    output("  Source files (SLOC > 20) without tests:")
    _report_untested_files(metrics.untested_files)


_TEST_BREAKDOWN_LABELS = (
    ("Unit", "unit_tests"),
    ("Functional", "functional_tests"),
    ("Integration", "integration_tests"),
    ("E2E", "e2e_tests"),
    ("Regression", "regression_tests"),
)


def _report_untested_files(untested_files: list[tuple[str, int]]) -> None:
    """Display source files without tests."""
    if not untested_files:
        output("    None - all significant files have tests!")
        return
    for filepath, sloc in untested_files:
        output(f"    {filepath:60s} (SLOC: {sloc})")


def report_risk_metrics(metrics: RiskMetrics) -> None:
    """Display risk analysis metrics."""
    output("  Top 5 highest risk files (high complexity + low coverage):")
    if metrics.high_risk_files:
        for filepath, complexity, coverage, risk_score, sloc in metrics.high_risk_files:
            output(
                f"    {filepath:60s} "
                f"(complexity: {complexity}, coverage: {coverage:.1f}%, risk: {risk_score:.1f}, SLOC: {sloc})"
            )
    else:
        output(f"    {Colors.YELLOW}N/A (requires coverage.xml and radon){Colors.NC}")


def report_complexity_metrics(metrics: ComplexityMetrics) -> None:
    """Display cyclomatic complexity metrics."""
    output_header("Cyclomatic Complexity")
    if metrics.top5_complex:
        output("  Top 5 most complex files:")
        for filepath, max_cc in metrics.top5_complex:
            output(f"    {filepath:60s} (max: {max_cc})")
        output(f"  Files with complexity > 5: {metrics.files_high_cc}")
        output(f"  Total code paths: {metrics.total_paths}")
    else:
        output(f"  {Colors.YELLOW}radon not installed - skipping complexity analysis{Colors.NC}")


def report_coverage_metrics(metrics: CoverageMetrics) -> None:
    """Display code coverage metrics."""
    output_header("Code Coverage")
    if metrics.test_results:
        output(f"  {metrics.test_results}")
    output(f"  Overall coverage: {metrics.overall_coverage}")
    _report_coverage_distribution(metrics)


_COVERAGE_RANGE_ORDER = (
    "100%",
    "90-99%",
    "80-89%",
    "70-79%",
    "60-69%",
    "50-59%",
    "40-49%",
    "30-39%",
    "20-29%",
    "10-19%",
    "0-9%",
)


def _report_coverage_distribution(metrics: CoverageMetrics) -> None:
    """Display coverage distribution by range."""
    if not metrics.coverage_distribution:
        return
    output("  Coverage distribution:")
    for range_key in _COVERAGE_RANGE_ORDER:
        if range_key in metrics.coverage_distribution:
            count = metrics.coverage_distribution[range_key]
            sloc = metrics.coverage_sloc_distribution.get(range_key, 0)
            output(f"    {range_key:8s}: {count:3d} files, {sloc:5d} SLOC")


def report_summary(metrics: ProjectMetrics) -> None:
    """Display summary statistics."""
    output_section_header("=== Summary ===")

    total_tests = _total_tests(metrics.tests)

    output(
        f"  Source files: {metrics.source.total_files} | "
        f"Test files: {metrics.tests.total_test_files} | "
        f"Tests: {total_tests}"
    )

    if metrics.complexity.total_paths:
        test_path_ratio = total_tests / metrics.complexity.total_paths
        output(f"  Code paths: {metrics.complexity.total_paths}")
        output(
            f"  Test/Path ratio: {test_path_ratio:.2f} "
            f"({total_tests} tests / {metrics.complexity.total_paths} code paths)"
        )

    if metrics.coverage.overall_coverage != "N/A":
        output(f"  Coverage: {metrics.coverage.overall_coverage}")

    output("")


def _total_tests(metrics: TestMetrics) -> int:
    """The number of tests of every type."""
    return sum(getattr(metrics, attr_name) for _label, attr_name in _TEST_BREAKDOWN_LABELS)


def generate_report(metrics: ProjectMetrics) -> None:
    """Generate and display the complete metrics report."""
    output_section_header("=== Project Metrics Summary ===")

    report_source_metrics(metrics.source)
    report_complexity_exclusions(metrics.source)
    report_test_metrics(metrics.tests)
    report_risk_metrics(metrics.risk)
    report_complexity_metrics(metrics.complexity)
    report_coverage_metrics(metrics.coverage)
    report_summary(metrics)


# ============================================================================
# MARKDOWN REPORT (--markdown FILE, used for docs/generated/metrics.md)
# ============================================================================


def _md_table(headers: tuple[str, ...], rows: Sequence[tuple[object, ...]]) -> list[str]:
    """A markdown table, or a note when there are no rows."""
    if not rows:
        return ["_None._", ""]
    lines = ["| " + " | ".join(headers) + " |", "|" + "|".join("---" for _ in headers) + "|"]
    lines.extend("| " + " | ".join(str(cell) for cell in row) + " |" for row in rows)
    return [*lines, ""]


def _md_summary(metrics: ProjectMetrics) -> list[str]:
    """The summary section: the headline numbers."""
    total_tests = _total_tests(metrics.tests)
    paths = metrics.complexity.total_paths
    rows: list[tuple[object, ...]] = [
        ("Source files", metrics.source.total_files),
        ("Test files", metrics.tests.total_test_files),
        ("Test functions", total_tests),
        ("Code paths", paths or "N/A"),
        ("Test/path ratio", f"{total_tests / paths:.2f}" if paths else "N/A"),
        ("Coverage", metrics.coverage.overall_coverage),
    ]
    return ["## Summary", "", *_md_table(("Metric", "Value"), rows)]


def _md_source(metrics: SourceMetrics) -> list[str]:
    """The source code section."""
    rows: list[tuple[object, ...]] = [
        ("Files", metrics.total_files),
        ("Total SLOC", metrics.total_sloc),
        ("Maximum lines in a file", metrics.max_lines),
        ("Average lines per file", metrics.avg_lines),
        ("Average code paths per file", f"{metrics.avg_code_paths:.1f}"),
        ("Maximum code paths in a file", metrics.max_code_paths),
        ("Code duplication score", metrics.duplication_score),
    ]
    imports = [(f"`{filepath}`", count) for filepath, count in metrics.top_imports]
    return [
        "## Source code",
        "",
        *_md_table(("Metric", "Value"), rows),
        "### Files with the most imports",
        "",
        *_md_table(("File", "Imports"), imports),
    ]


def _md_complexity(metrics: ProjectMetrics) -> list[str]:
    """The cyclomatic complexity section, with any functions excluded from the checks."""
    complexity = metrics.complexity
    files = [(f"`{filepath}`", max_cc) for filepath, max_cc in complexity.top5_complex]
    lines = [
        "## Cyclomatic complexity",
        "",
        f"Files with a function of complexity above 5: {complexity.files_high_cc}",
        "",
        "### Most complex files",
        "",
        *_md_table(("File", "Highest function complexity"), files),
    ]
    excluded = metrics.source.complexity_exclusions
    if excluded:
        lines += ["### Functions excluded from complexity checks", "", *[f"- `{func}`" for func in excluded], ""]
    return lines


def _md_tests(metrics: TestMetrics) -> list[str]:
    """The test code section."""
    breakdown = [(label, count) for label, attr in _TEST_BREAKDOWN_LABELS if (count := getattr(metrics, attr)) > 0]
    untested = [(f"`{filepath}`", sloc) for filepath, sloc in metrics.untested_files]
    return [
        "## Tests",
        "",
        f"Test files: {metrics.total_test_files}, total SLOC: {metrics.total_sloc}",
        "",
        *_md_table(("Type", "Test functions"), breakdown),
        "### Source files (SLOC > 20) without tests",
        "",
        *_md_table(("File", "SLOC"), untested),
    ]


def _md_coverage(metrics: CoverageMetrics) -> list[str]:
    """The coverage section."""
    distribution = [
        (range_key, metrics.coverage_distribution[range_key], metrics.coverage_sloc_distribution.get(range_key, 0))
        for range_key in _COVERAGE_RANGE_ORDER
        if range_key in metrics.coverage_distribution
    ]
    results = [metrics.test_results, ""] if metrics.test_results else []
    return [
        "## Coverage",
        "",
        *results,
        f"Overall coverage: {metrics.overall_coverage}",
        "",
        *_md_table(("Coverage", "Files", "SLOC"), distribution),
    ]


def _md_risk(metrics: RiskMetrics) -> list[str]:
    """The risk section: files combining high complexity and low coverage."""
    rows = [
        (f"`{filepath}`", complexity, f"{coverage:.1f}%", f"{risk_score:.1f}", sloc)
        for filepath, complexity, coverage, risk_score, sloc in metrics.high_risk_files
    ]
    return [
        "## Highest risk files",
        "",
        "Files combining high complexity with low coverage.",
        "",
        *_md_table(("File", "Complexity", "Coverage", "Risk", "SLOC"), rows),
    ]


def markdown_report(metrics: ProjectMetrics) -> str:
    """The complete metrics report as a markdown page."""
    timestamp = datetime.now(tz=UTC).astimezone().strftime("%Y-%m-%d %H:%M:%S")
    lines = [
        "# Project Metrics",
        "",
        f"> **Auto-generated** on {timestamp} by `scripts/dev-metrics.py`",
        "",
        *_md_summary(metrics),
        *_md_source(metrics.source),
        *_md_complexity(metrics),
        *_md_tests(metrics.tests),
        *_md_coverage(metrics.coverage),
        *_md_risk(metrics.risk),
    ]
    return "\n".join(lines).rstrip() + "\n"


def write_markdown_report(metrics: ProjectMetrics, markdown_path: Path) -> None:
    """Write the markdown report, creating its directory if needed."""
    markdown_path.parent.mkdir(parents=True, exist_ok=True)
    markdown_path.write_text(markdown_report(metrics), encoding="utf-8")
    output(f"{Colors.GREEN}Markdown report written to {markdown_path}{Colors.NC}")


# ============================================================================
# MAIN
# ============================================================================


def load_config_from_pyproject() -> dict[str, str | list[str]]:
    """Load dev-metrics configuration from pyproject.toml."""
    try:
        with open("pyproject.toml", "rb") as f:
            data: dict[str, str | list[str]] = tomllib.load(f).get("tool", {}).get("dev-metrics", {})
            return data
    except FileNotFoundError:
        return {}


def save_config_to_pyproject(config: MetricsConfig) -> None:
    """Save resolved configuration to pyproject.toml [tool.dev-metrics] section.

    Creates or replaces the [tool.dev-metrics] section with current configuration.
    """
    try:
        # Read existing pyproject.toml
        with open("pyproject.toml", encoding="utf-8") as f:
            content = f.read()

        new_section = _build_dev_metrics_section(config)

        # Check if [tool.dev-metrics] section exists
        if "[tool.dev-metrics]" in content:
            # Section exists, replace it
            # Match from [tool.dev-metrics] to the next section or end of file
            pattern = r"\[tool\.dev-metrics\].*?(?=\n\[|\Z)"
            content = re.sub(pattern, new_section.rstrip(), content, flags=re.DOTALL)
        else:
            # Section doesn't exist, append it
            content = content.rstrip() + "\n\n" + new_section

        # Write back to pyproject.toml
        with open("pyproject.toml", "w", encoding="utf-8") as f:
            f.write(content)
    except Exception as e:
        # Don't fail the entire script if we can't save config
        print(f"Warning: Could not save configuration to pyproject.toml: {e}", file=sys.stderr)


def _build_dev_metrics_section(config: MetricsConfig) -> str:
    """Build the [tool.dev-metrics] section content."""
    lines = ["[tool.dev-metrics]"]
    lines.append("# Paths for metrics calculation")
    lines.append(f"src-paths = {_format_toml_value([str(p) for p in config.src_paths])}")
    lines.append(f"tests-paths = {_format_toml_value([str(p) for p in config.tests_paths])}")
    lines.append("# Tool paths (can be overridden for custom installations)")
    lines.append(f"radon-path = {_format_toml_value(config.radon_list)}")
    lines.append(f"pylint-path = {_format_toml_value(config.pylint_list)}")
    lines.append(f"pytest-path = {_format_toml_value(config.pytest_list)}")
    lines.append("# Test file configuration")
    lines.append(f'test-pattern = "{config.test_pattern}"')
    lines.append("# Filter to specific test type subdirectory")
    lines.append(f"test-type = {_format_toml_value(config.test_types)}")
    lines.append(f'package = "{config.package}"  # Optional: auto-detected from src/ directory or project name')
    lines.append("# Optional: files to exclude from untested report")
    lines.append(f"excluded-files = {_format_toml_value(config.excluded_files)}")
    lines.append("")
    return "\n".join(lines)


def _format_toml_value(value: list[str]) -> str:
    """Format a list of strings as TOML array or string."""
    if len(value) == 1:
        # Single item - check if it has spaces
        return _format_toml_single(value[0])
    # Multiple items, format as array
    formatted_items = [f'"{item}"' for item in value]
    if len(formatted_items) <= 3:
        # Short list, single line
        return f"[{', '.join(formatted_items)}]"
    # Long list, multi-line
    items_str = ",\n    ".join(formatted_items)
    return f"[\n    {items_str}\n]"


def _format_toml_single(item: str) -> str:
    """Format a single string as a TOML string, or a one-item array if it has spaces."""
    if " " in item:
        # Has spaces, keep as list for clarity
        return f'["{item}"]'
    # No spaces, can be a simple string
    return f'"{item}"'


def as_list(value: str | list[str] | None) -> list[str]:
    if value is None:
        return []
    if isinstance(value, str):
        return value.split(" ")
    return value


def as_str(value: str | list[str] | None) -> str:
    if value is None:
        return ""
    if isinstance(value, list):
        return " ".join(value)
    return value


def as_paths(value: str | list[str] | None) -> list[Path]:
    if value is None:
        return []
    if isinstance(value, str):
        return [Path(p) for p in value.split(",")]
    return [Path(p) for p in value]


def parse_arguments() -> tuple[MetricsConfig, bool, bool, Path | None]:
    """Parse command line arguments and load configuration.

    Returns:
        Tuple of (config, show_config_only, persist, markdown_path)
    """
    args = _build_parser().parse_args()

    # Load config from pyproject.toml
    pyproject_config = load_config_from_pyproject()

    # Apply configuration priority: CLI args > pyproject.toml > defaults
    config = _resolve_config(args, pyproject_config)

    return config, args.show, args.persist, args.markdown


def _cli_paths(values: list[str]) -> list[Path]:
    """Convert CLI path strings to Paths."""
    return [Path(p) for p in values]


def _cli_value(value: Any) -> Any:
    """Return a CLI value unchanged."""
    return value


# (MetricsConfig field / argparse dest, pyproject key, CLI converter, pyproject converter, default factory)
# Resolved in order; a default factory receives the values resolved so far.
_CONFIG_OPTIONS: tuple[
    tuple[str, str, Callable[[Any], Any], Callable[[Any], Any], Callable[[dict[str, Any]], Any]], ...
] = (
    ("src_paths", "src-paths", _cli_paths, as_paths, lambda _resolved: [Path("src")]),
    ("tests_paths", "tests-paths", _cli_paths, as_paths, lambda _resolved: [Path("tests")]),
    ("radon_list", "radon-path", _cli_value, as_list, lambda _resolved: ["radon"]),
    ("pylint_list", "pylint-path", _cli_value, as_list, lambda _resolved: ["pylint"]),
    ("pytest_list", "pytest-path", _cli_value, as_list, lambda _resolved: ["pytest"]),
    ("test_pattern", "test-pattern", _cli_value, as_str, lambda _resolved: "test_*.py"),
    (
        "test_types",
        "test-type",
        _cli_value,
        as_list,
        lambda _resolved: ["unit", "functional", "integration", "e2e"],
    ),
    ("package", "package", _cli_value, as_str, lambda resolved: detect_package_name(resolved["src_paths"])),
    (
        "excluded_files",
        "excluded-files",
        _cli_value,
        as_list,
        lambda _resolved: ["__init__.py", "__main__.py", "_version.py"],
    ),
)


def _resolve_config(args: Namespace, pyproject_config: dict[str, str | list[str]]) -> MetricsConfig:
    """Resolve configuration with priority: CLI args > pyproject.toml > defaults."""
    resolved: dict[str, Any] = {}
    for dest, key, from_cli, from_pyproject, default in _CONFIG_OPTIONS:
        cli_value = getattr(args, dest)
        if cli_value:
            resolved[dest] = from_cli(cli_value)
        elif key in pyproject_config:
            resolved[dest] = from_pyproject(pyproject_config.get(key))
        else:
            resolved[dest] = default(resolved)
    return MetricsConfig(**resolved)


def _build_parser() -> ArgumentParser:
    """Build the command line argument parser."""
    mapping_str = "\n".join(
        [
            "{:<17s} => {}".format(*args)
            for args in (
                ("--src", "tool.dev-metrics.src-paths"),
                ("--tests", "tool.dev-metrics.tests-paths"),
                ("--radon", "tool.dev-metrics.radon-path"),
                ("--pylint", "tool.dev-metrics.pylint-path"),
                ("--pytest", "tool.dev-metrics.pytest-path"),
                ("--test-pattern", "tool.dev-metrics.test-pattern"),
                ("--test-type", "tool.dev-metrics.test-type"),
                ("--package", "tool.dev-metrics.package"),
                ("--excluded-files", "tool.dev-metrics.excluded-files"),
            )
        ]
    )
    parser = ArgumentParser(
        description="Generate project metrics summary.\n\n"
        "Provides a concise overview of project statistics including:\n"
        "- Source code metrics (files, SLOC, complexity)\n"
        "- Test code metrics (coverage, test counts)\n"
        "- Code quality metrics (duplication, risk analysis)",
        epilog=dedent(""" \
            pyproject.toml mapping:

            """)
        + mapping_str
        + dedent("""

            Examples:

            # Run with defaults from pyproject.toml:
            dev-metrics.py

            # Show resolved configuration without running:
            dev-metrics.py --show

            # Override source paths:
            dev-metrics.py --src src lib --tests tests

            # Specify custom test pattern:
            dev-metrics.py --test-pattern 'test_*.py' --test-type unit integration
         """),
        add_help=False,
        allow_abbrev=False,
    )
    paths_group = parser.add_argument_group("Paths options", "Configure source and test directory locations")
    tool_group = parser.add_argument_group("Tool options", "Specify paths to external analysis tools")
    test_group = parser.add_argument_group("Test selection options", "Configure test discovery and filtering")
    package_group = parser.add_argument_group("Package options", "Configure package detection and file exclusions")

    parser.add_argument(
        "--show",
        action="store_true",
        help="Display resolved configuration from CLI args and pyproject.toml, then exit",
    )
    parser.add_argument(
        "--persist",
        action="store_true",
        help="Save the resolved configuration to pyproject.toml [tool.dev-metrics] section",
    )
    parser.add_argument(
        "--markdown",
        type=Path,
        metavar="FILE",
        help="Also write the report as markdown to FILE (ex: docs/generated/metrics.md)",
    )
    parser.add_argument("-h", "--help", action="help", help="Display this help message")
    paths_group.add_argument(
        "--src",
        dest="src_paths",
        action="extend",
        nargs="+",
        metavar="DIR1[ DIR2 ...]",
        help="Path(s) to source code directories (default: src)",
    )
    paths_group.add_argument(
        "--tests",
        dest="tests_paths",
        nargs="+",
        metavar="DIR1[ DIR2 ...]",
        help="Path(s) to test directories (default: tests)",
    )
    tool_group.add_argument(
        "--radon",
        dest="radon_list",
        nargs="+",
        help="Path to radon executable (for complexity analysis) - can specify multiple (default: radon)",
    )
    tool_group.add_argument(
        "--pylint",
        dest="pylint_list",
        nargs="+",
        metavar="PATH1[ PATH2 ...]",
        help="Path to pylint executable (for code quality checks) - can specify multiple (default: pylint)",
    )
    tool_group.add_argument(
        "--pytest",
        dest="pytest_list",
        nargs="+",
        metavar="PATH1[ PATH2 ...]",
        help="Path to pytest executable (for test execution) (default: pytest)",
    )
    test_group.add_argument(
        "--test-pattern",
        dest="test_pattern",
        type=str,
        metavar="PATTERN",
        help="Glob pattern for discovering test files (default: test_*.py)",
    )
    test_group.add_argument(
        "--test-type",
        dest="test_types",
        nargs="+",
        metavar="TYPE1[ TYPE2 ...]",
        help="Test type subdirectory names to include (default: unit functional integration e2e)",
    )
    package_group.add_argument(
        "--package",
        dest="package",
        metavar="NAME",
        help="Top-level package name (auto-detected from pyproject.toml if not specified)",
    )
    package_group.add_argument(
        "--excluded-files",
        dest="excluded_files",
        action="extend",
        nargs="+",
        metavar="FILE1[ FILE2 ...]",
        help="Files to exclude from untested files report (default: __init__.py __main__.py _version.py)",
    )

    return parser


def show_config(config: MetricsConfig) -> None:
    """Display the resolved configuration."""
    output_section_header("=== Resolved Configuration ===")

    output(f"{Colors.BOLD}Source Paths:{Colors.NC}")
    for path in config.src_paths:
        output(f"  - {path}")

    output(f"\n{Colors.BOLD}Test Paths:{Colors.NC}")
    for path in config.tests_paths:
        output(f"  - {path}")

    output(f"\n{Colors.BOLD}Tool Commands:{Colors.NC}")
    output(f"  Radon:  {' '.join(config.radon_list)}")
    output(f"  Pylint: {' '.join(config.pylint_list)}")
    output(f"  Pytest: {' '.join(config.pytest_list)}")

    output(f"\n{Colors.BOLD}Test Configuration:{Colors.NC}")
    output(f"  Pattern:    {config.test_pattern}")
    output(f"  Test Types: {', '.join(config.test_types) if config.test_types else 'All'}")

    output(f"\n{Colors.BOLD}Package Configuration:{Colors.NC}")
    output(f"  Package Name:    {config.package}")
    output(f"  Excluded Files:  {', '.join(config.excluded_files)}")

    output("")


def main() -> None:
    """Main entry point for metrics script."""
    # Load configuration
    config, show_only, persist, markdown_path = parse_arguments()

    # If --persist flag is set, save resolved configuration to pyproject.toml
    if persist:
        save_config_to_pyproject(config)
        output(f"{Colors.GREEN}Configuration saved to pyproject.toml [tool.dev-metrics]{Colors.NC}")

    # If --show flag is set, display config and exit
    if show_only:
        show_config(config)
        return

    # Phase 1: Gather all data
    metrics = gather_all_metrics(config)

    # Phase 2: Generate report
    generate_report(metrics)
    if markdown_path:
        write_markdown_report(metrics, markdown_path)


if __name__ == "__main__":
    main()
