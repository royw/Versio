<!--
SPDX-FileCopyrightText: 2024-2026 Roy Wright
SPDX-FileCopyrightText: 2026 Roy Wright

SPDX-License-Identifier: MIT
-->

# Welcome to this project's development environment

What I'll attempt to do is explain the tool choices, their configuration, and
their interactions. Please note that development environments are a snapshot of
what is working, hopefully best working, as of now. Undoubtedly better tools,
different processes, and just personal preferences will change. So the best I
can hope for is preparing you for the start of this voyage! ;-)

<!-- TOC -->

- [Welcome to this project's development environment](#welcome-to-this-projects-development-environment)

  - [Background](#background)
    - [In the beginning](#in-the-beginning)
    - [Today](#today)
  - [Development Environment Requirements](#development-environment-requirements)
  - [Getting Started](#getting-started)
  - [20,000 meter view](#20000-meter-view)
    - [Task](#task)
    - [Adding a dependency](#adding-a-dependency)
    - [Summary](#summary)
  - [Under the hood](#under-the-hood)
    - [Top level tables](#top-level-tables)
    - [virtual environments](#virtual-environments)
    - [src/ layout](#src-layout)
    - [testing](#testing)
      - [tox](#tox)
      - [matrix testing](#matrix-testing)
      - [coverage](#coverage)
    - [lint](#lint)
      - [run-mypy-all-python-versions.sh](#run-mypy-all-python-versionssh)
      - [fail_on_refex_match.sh](#fail_on_refex_matchsh)
    - [zensical](#zensical)
    - [pre-commit](#pre-commit)
    - [uv.lock](#uvlock)
    - [reuse](#reuse)
    - [git](#git)
    - [Build tools](#build-tools)
      - [FawltyDeps](#fawltydeps)
    - [Documentation tools](#documentation-tools)

<!-- /TOC -->

## Background

When the muse strikes, I don't want to spend time setting up the development
environment. I just want to jump into the project. Versio's development
environment comes from my cookiecutter template,
[cookiecutter-clibones](https://github.com/royw/cookiecutter-clibones) (by way
of [version_bumper](https://github.com/royw/version_bumper)), without the
template's command line application parts, as Versio is a library.

### In the beginning

There was a confusing mess loosely referred to as python packaging. If curious,
a couple of excellent articles by Chris Warrick are:

- [How to improve Python packaging, or why fourteen tools are at least twelve too many](https://chriswarrick.com/blog/2023/01/15/how-to-improve-python-packaging/)
- [Python Packaging, One Year Later: A Look Back at 2023 in Python Packaging](https://chriswarrick.com/blog/2024/01/15/python-packaging-one-year-later/)

### Today

Things are a lot better. Still fractured. Still messy. But some experimenting
going on, which is good.

_"Hope springs eternal in the human breast: Man never is, but always to be
blest."_ - Alexander Pope _"An Essay on Man"_

Metadata is consolidating into a single
[pyproject.toml](https://pypi.python.org/pypi/pyproject.toml) file. Tool
configurations are also migrating to `pyproject.toml`. For the current state of
packaging, see [Python Packaging User Guide](https://packaging.python.org/) from
the [Python Packaging Authority](https://www.pypa.io) (PyPA).

This project uses [uv](https://docs.astral.sh/uv/) exclusively: it manages the
virtual environment and dependencies while hatchling remains the PEP 517 build
backend. All metadata and dependencies live in the standard `[project]` table;
there is no `[tool.poetry]` table.

One more detail, I'm very much old school (ok, before python existed). The
proper way to build a project is:

```console
config
make
make test
make install
```

Nice and simple. Definitely not python package manager style. Luckily there are
tools available to help convert package manager commands into something simpler,
more elegant. I'm currently settled on [Task](https://taskfile.dev/).

Ok, final detail, I have spent years hating Sphinx. If you don't understand why,
then you've been lucky enough not to have to use sphinx. The great news is
[Zensical](https://zensical.org/), a markdown based documentation tool from the
creators of Material for MkDocs, works fantastic!

## Development Environment Requirements

Support:

- [Task](https://taskfile.dev/)
- [uv](https://docs.astral.sh/uv/)
- [PyCharm](https://www.jetbrains.com/pycharm/)
- [Zensical](https://zensical.org/)
- [pytest](https://docs.pytest.org)
- [git](https://git-scm.com/)
  - [pre-commit](https://pre-commit.com/)
- [pyenv-installer](https://github.com/pyenv/pyenv-installer)
- testing multiple versions of python
  - [tox](https://tox.wiki), or `task test:all` which uses the interpreters
    listed in `.python-versions`
- [radon](https://radon.readthedocs.io) code metrics
- [Ruff](https://docs.astral.sh/ruff/) code formatting
- Both [Ruff](https://docs.astral.sh/ruff/) and
  [MyPy](https://www.mypy-lang.org/) linters

## Getting Started

With [Task](https://taskfile.dev/) and [uv](https://docs.astral.sh/uv/)
installed, clone the project and build it:

```console
git clone https://github.com/royw/Versio.git
cd Versio
task env:install
task make
```

A couple of useful commands:

```console
task                # shows available tasks
less Taskfile.yml   # shows the commands that form each task.  Feel free to customize.
```

## 20,000 meter view

### Task

The project's automation uses [go-task](https://taskfile.dev/) with a
domain-split taskfile architecture. The root `Taskfile.yml` defines
project-level tasks and variables, while `taskfiles/Taskfile-*.yml` files
provide namespaced task collections:

| Namespace | Taskfile | Purpose |
| --------- | ----------------------- | --------------------------------------- |
| `docs:` | `Taskfile-docs.yml` | Zensical documentation build/serve |
| `env:` | `Taskfile-env.yml` | Virtual environment setup and cleanup |
| `format:` | `Taskfile-format.yml` | ruff, mdformat, and blacken-docs |
| `git:` | `Taskfile-git.yml` | git hooks management |
| `lint:` | `Taskfile-lint.yml` | ruff, mypy, deadcode, pylint, and more |
| `metrics:` | `Taskfile-metrics.yml` | radon and complexipy code metrics |
| `release:` | `Taskfile-release.yml` | release preparation, tagging, PyPI |
| `test:` | `Taskfile-test.yml` | pytest runs (sequential, parallel, tox) |
| `version:` | `Taskfile-version.yml` | version display and version-bumper |

Shell logic is kept out of the taskfiles; small Python helpers under
`taskfiles/helpers/` handle file operations, version extraction, and lint
support so the tasks stay portable.

Let's start with just running task:

```console
➤ task
task: Available tasks for this project:
* build:              Build distribution packages
* check:              Run all code quality checks
* make:               Complete build pipeline - run all checks, build, and show version
* ...
```

For discovery, `task --list` shows everything, `task help` and
`task help <namespace>` (from the
[taskfile-help](https://github.com/royw/taskfile_help) tool) show tasks grouped
by namespace, and `task search <pattern>` finds tasks by keyword.

After cloning, let's just go for broke and:

```console
➤ task make
```

Now the make task is the main rinse and repeat task, i.e., make it, correct
errors, make it,...

Development uses [uv](https://docs.astral.sh/uv/) exclusively — there is no
front-end switching anymore. `scripts/swap_build_system.py` is still available
if you ever need to switch the PEP 517 build backend.

So now the project is building clean, whoooop! Before proceeding, let's take a
look at what the make task does:

```console
➤ task make --summary
task: make

Complete build pipeline - run all checks, build, and show version

commands:
 - Task: env:check
 - Task: check
 - Task: execute-pre-commit
 - Task: build
 - Task: env:sync
 - Task: check-licenses
 - Task: test:coverage
 - Task: metrics:summary
 - Task: docs:build
 - Task: version:current
```

Yes, I like my make to do a lot. Feel free to change to your preferences.

Real quick

- `env:check` verifies the required tools are installed.
- `check` runs the quality gate: emoji fix, `format`, `lint`,
  `metrics:complexity`, and `test:coverage`. `test:coverage` fails if line and
  branch coverage of the package drop below 100% (`fail_under` in
  `pyproject.toml`). `metrics:complexity` fails if any
  function in `src/`, `scripts/`, or `taskfiles/helpers/` has a cyclomatic
  (radon) or cognitive (complexipy) complexity above 5; `tests/` is held to the
  cognitive limit. ruff's `C901` check uses the same limit.
- `execute-pre-commit` this is the task that pre-commit calls, so doing here too
  reduces blocked commits...
- `build` runs `uv build` to create the wheel and sdist in `dist/`.
- `env:sync` updates your virtual environment. Necessary to make current
  pyproject.toml values available to metadata.
- `check-licenses` useful when using REUSE to catch new files without
  copyright/license header.
- `test:coverage` runs pytest with coverage reports in `metrics/`.
- `metrics:summary` generates radon JSON reports into `metrics/`.
- `docs:build` generates project documentation into `site/`. To view, run
  `task docs:serve` or `task docs`.
- `version:current` prints the version from pyproject.toml.

The `docs` namespace wraps Zensical:

- `task docs` (or `task docs:serve`) starts the dev server with live reload
- `task docs:build` builds the site into `site/`, after `task docs:generate`
  writes the Reports pages into the git-ignored `docs/generated/`: `tests.md`
  (from the test docstrings) and `metrics.md` (from
  `scripts/dev-metrics.py --markdown`)
- `task docs:open` serves and opens the browser
- `task docs:watch` builds then serves

The `floorplan` namespace works with the floorplan Claude Code plugin, which
draws an interactive map of the codebase into the
git-ignored `floorplan/`. The tasks only run where the plugin is installed;
elsewhere they stop with a message, and no other task depends on them:

- `task floorplan:create` starts Claude Code to make the map (needs `claude`)
- `task floorplan:update` refreshes the map after code changes, without Claude;
  it lists any new files that still need a description from Claude
- `task floorplan` (or `task floorplan:serve`) opens the map in the browser
- `task floorplan:stop` stops the map's background server

Environment management lives in the `env` namespace:

```console
➤ task env:install   # first-time setup: check tools + sync
➤ task env:sync      # uv sync --all-extras into .venv/
➤ task env:resync    # delete .venv/ and sync fresh
➤ task env:clean     # remove caches, dist/, site/
```

The `clean` task at the root additionally removes `.tox`, `metrics/`,
`test-install/`, lock files, and other generated files:

```console
➤ task clean
➤ task env:install
➤ task make
```

The reuse tasks support using the SPDX reuse system. You may enable or disable
using the system. The `lint:reuse` task is usually called by the `lint` task and
just conditionally runs "reuse lint" if reuse is enabled in the pyproject.toml
file's `tool.taskfile` table. If you do not want reuse, you might want to remove
it from the `.pre-commit-config.yaml` file.

`version:pypi` queries pypi.org for the latest version of a package:

```console
➤ task version:pypi -- requests
requests>=2.32.3
```

The output is a version specifier that can be copied into
`project.dependencies`, or use `uv add` to add a dependency directly.

The `test` namespace runs pytest:

- `task test` (or `task test:sequential`) — all tests, no coverage
- `task test:parallel` — all tests with pytest-xdist
- `task test:coverage` — tests with coverage reports
- `task test:all` — tests under every Python listed in `.python-versions`
- `task test:tox` — the tox matrix from `tox.ini`

`version:bump`, `version:bump:minor`, and `version:bump:major` use
version-bumper (this project, dogfooding) to bump the version in pyproject.toml
and commit the change; `release:prepare` then validates the working tree,
updates `CHANGELOG.md`, and builds the release, and `release:tag` pushes the
release tag to GitHub.

The CI workflow (`.github/workflows/ci.yml`) runs on every push to `master` and
every pull request: all the pre-commit hooks (failing on any change a hook would
make), `task metrics:complexity`, `task docs:build` (zensical in strict mode, so
any warning such as a broken link fails it), and the tests under every Python in
`.python-versions` with the coverage floor. After it passes on `master`, the
coverage badge workflow (`.github/workflows/coverage-badge.yml`) writes the
measured coverage to `coverage.json` on the `badges` branch, which the README's
coverage badge reads. That branch holds only this file and is force-pushed on
each update.

The docs workflow (`.github/workflows/docs.yml`) runs after CI passes on
`master`: it builds the site with `task docs:build` and deploys it to GitHub Pages
at <https://royw.github.io/Versio/>. Run it by hand from the Actions tab
(Docs → Run workflow) to redeploy.

The tag runs the release workflow (`.github/workflows/release.yml`). It runs the
CI workflow on the tagged commit, checks that the tag matches the project
version, builds, publishes to PyPI by trusted publishing, and
creates the GitHub release with the version's `CHANGELOG.md` section as notes.
For a tag pushed earlier, run it by hand from the Actions tab (Release → Run
workflow) with the tag name. Publishing needs a one-time setup, described at the
top of the workflow file: a trusted publisher on pypi.org and a `pypi`
environment on GitHub.

### Adding a dependency

Optionally run `task version:pypi` to retrieve the latest version of a package
on pypi. Ex:

```console
➤ task version:pypi -- requests
requests>=2.32.3
```

Note the output is a version specifier all ready to be copied into
pyproject.toml.

Either run `uv add <package>` (add `--optional dev` for a dev dependency) or
manually edit `pyproject.toml` and run `uv lock`. Then run

```console
task make
```

to make sure everything still passes.

### Summary

Yes, there are more tasks than I like. In real use, you usually settle on one
development system and once settled in, your workflow should be something like:

```text
edit
task make
...
edit
task make
task test

task docs
...
edit
task docs

git add
git commit
git push
```

## Under the hood

Let's start with the mother of all config files, `pyproject.toml`. Yes,
`pyproject.toml` is intended to eventually hold all the configurations for all
of a project's development tools (ex: pytest, pylint, ruff,...), not just the
package managers.

### Top level tables

For practical purposes, `pyproject.toml` has three top level tables:

- build-system
- project
- tool

The `build-system` specifies which build backend is in use by the project.
`scripts/swap_build_system.py` can rewrite this table if you ever need a
different PEP 517 backend.

The `project` contains the project metadata and dependencies that are used by
the build backend, uv, and the other tools.

And the `tool` table contains everything else. The naming convention is
`tool.{name}` where name is the tool/utility name (ex: `tool.ruff` for the ruff
tool's configuration).

### virtual environments

uv creates and manages the project's `.venv/` virtual environment. The same
`.venv/` can be shared with PyCharm:

```text
Settings - Project - Python Interpreter - Virtual Environment - Existing - Location:  .venv
```

Note, if you `task clean`, which deletes the .venv/ directory, then you ought to
recreate the virtual environment before using pycharm. The easiest is to run
`task env:sync`.

### src/ layout

The file structure is:

```text
.
.venv/                    # virtual environment managed by uv, shared with the IDE
.reuse/                   # generated reuse templates
dist/                     # generated distribution files
docs/                     # documentation source files (symlinks to root *.md)
LICENSES/                 # license files
metrics/                  # generated metrics reports
node_modules              # generated by pre-commit
scripts/                  # project build scripts
site/                     # generated documentation
src/                      # project source files
taskfiles/                # domain taskfiles (Taskfile-*.yml) and helpers/
tests/                    # unit test files
.coverage                 # generated coverage database file
.gitignore                # files not to check in to git
.pre-commit-config.yaml   # pre-commit config file
.pymarkdown.json          # pymarkdownlnt markdown lint config
.python-version           # optional local uv python pin (git-ignored, not required)
.python-versions          # python versions used by `task test:all`
.shellcheckrc             # shellcheck configuration
CHANGELOG.md              # project changelog
DEV-README.md             # this file
zensical.toml             # zensical documentation system config file
uv.lock                   # uv resolved dependency lock file
README.md                 # Standard README file in markdown format
reuse.spdx                # generated bill of materials
Taskfile.yml              # root taskfile
tox.ini                   # tox configuration file
```

### testing

Pytest is used for unit testing. The test cases are in the `tests/` directory.
Configuration is in `pyproject.toml:tool.pytest.ini_options` table instead of
the traditional `pytest.ini` file.

#### tox

Multiple python testing is via tox, with `tox.ini` being the configuration file.
Run it with `task test:tox`.

#### matrix testing

`task test:all` runs pytest under each python listed in `.python-versions` using
`uv run --python`.

#### coverage

Code coverage is performed using the default python version to run pytest +
coverage, with reports written to `metrics/` via `task test:coverage`.

### lint

I'm a big fan of letting the computer find my issues, yes I like linters. So
there are a few linters in the lint task, some of which overlap.

```console
➤ task lint
```

runs ruff, mypy, pymarkdownlnt, emoji checks, deadcode, `__init__.py` package
checks, hardcoded `/tmp/` path checks, fawltydeps, the improper-capitalization
grep, shellcheck, and reuse lint over `src/`. Related tasks: `lint:tests`,
`lint:scripts`, `lint:mypy:all` (mypy across `.python-version` interpreters),
`lint:duplication`, and `lint:pylint`.

Note the use of two scripts. `scripts/run-mypy-all-python-versions.sh` and
`scripts/fail_on_regex_match.sh`. Both replace or mimic pre-commit tasks.

#### run-mypy-all-python-versions.sh

The default mypy pre-commit task requires hard-coding the python version in the
`.pre-commit-config.yaml` file. So created
`scripts/run-mypy-all-python-versions.sh` script that runs mypy for each python
major.minor version in the .python-version file which is controlled by pyenv.

#### fail_on_refex_match.sh

This is a simple test that searches for some common capitalization mistakes. The
intent is to find these problems in the build task instead of in the pre-commit.

### zensical

The configuration file for `zensical` is `zensical.toml`. The source files are
`docs/index.md` and `docs/DEV-README.md`, which are just symbolic links to the
project's `README.md` and `DEV-README.md` files. Also by default the project's
API is documented in the **code reference** section using the code's
docstrings. The HTML output is written to `site/` directory.

The `api-autonav` plugin generates the API reference pages and navigation
automatically, with `mkdocstrings` handling docstring extraction.

While the default documentation is simple, it should suffice for most simple
projects and is easily expandable for more complex projects.

### pre-commit

Pre-commit is one of those love/hate relationships. I like sanitizing changes
going into my repo. But really dislike commits being blocked. The solution is
for `task make` to run the pre-commit checks. So once you have a passing build,
it really ought to be committable.

The pre-commit checks are defined in `.pre-commit-config.yaml`.

### uv.lock

uv resolves dependencies then writes them into the `uv.lock` file, which is
kept in version control so that every environment resolves the exact same
dependency versions. The lockfile is regenerated with `uv lock` after editing
`pyproject.toml` dependencies, and `task env:sync` applies it.

### reuse

My verdict is still out on [REUSE](https://reuse.software/). I have been on
projects where legal wants all the licenses we are using. Not a fun exercise. So
REUSE aims to facilitate managing a project's licenses. The pain point is adding
a copyright/license header to every file. The sweet point is automated bill of
material reporting. Time will tell...

Until then, I made using reuse optional. I added a table and setting to the
pyproject.toml:

```toml
### local Taskfile.yml options (not Taskfile options)

[tool.taskfile]
# For reuse copyright/license checking set reuse to either "enabled" or "disabled"
# You should not directly edit this setting.  Instead, use the tasks "task reuse-enable" and
# "task reuse-disable" as they also update the .git/hooks/pre-commit to either skip or not
# skip the reuse hook.
reuse = "enabled"
```

All controlled with the `reuse-enable` and `reuse-disable` tasks.

### git

Currently, this project assumes git is the vcs. There are minimal direct usages
of git, so should be easily ported to another vcs. Also have intentionally
assumed not using GitHub, so no GitHub actions.

### Build tools

- [loguru](https://loguru.readthedocs.io) improved logging.
- [packaging](https://packaging.pypa.io/) PyPA version spec (PEP 440) handling.
- [pathvalidate](https://pathvalidate.readthedocs.io)
- [tomlkit](https://tomlkit.readthedocs.io) style-preserving TOML parsing.
- [pytest](https://docs.pytest.org) unit testing.
- [tox](https://tox.wiki) multiple python testing.
- [radon](https://radon.readthedocs.io) code metrics.
- [complexipy](https://github.com/rohaquinlop/complexipy) cognitive complexity.
- [Ruff](https://docs.astral.sh/ruff/) is an extremely fast Python linter and
  code formatter, written in Rust.
- [deadcode](https://github.com/albertas/deadcode) dead code detection.
- [pylint](https://pylint.readthedocs.io/) static analysis (duplicate code).
- [FawltyDeps](https://github.com/tweag/FawltyDeps) is a dependency checker for
  Python that finds undeclared and/or unused 3rd-party dependencies in your
  Python project.
- [Reuse](https://reuse.readthedocs.io/) is a tool for compliance with the
  [REUSE](https://reuse.software/) recommendations.
- [MyPy](https://www.mypy-lang.org/)

#### FawltyDeps

This tool does a great job in helping keep bloat out of your project. There is
one small issue with it, it does not distinguish project dependencies from
dev/test/doc/... dependencies. So you have to manually add any new tools to the
used list in your [pyproject.toml], like:

```toml
[tool.fawltydeps]
code = ["src"]  # Only search for imports under ./src
deps = ["pyproject.toml"]  # Only look for declared dependencies here
ignore_unused = ["radon", "pytest-cov", "pytest", "tox", "fawltydeps", "zensical",
  "mkdocstrings-python", "ruff", "deadcode", "pylint", "complexipy",]
```

### Documentation tools

After years of suffering with the complexity of sphinx and RST (the PyPA
recommended documentation tool), this project uses Zensical and MarkDown.
Whoooooop!

**_Here is a big THANK YOU to the Zensical team!_**

**_Fantastic!_**

Plugins do a nice job of
[automatic code reference](https://mkdocstrings.github.io/recipes/#automatic-code-reference-pages),
and the built-in theme from the mkdocs-material team!

Configuration is in the `zensical.toml` file and the `docs/` directory.

The `task docs` will serve the documentation with live reload at
<http://localhost:8000/>. Use `task docs:build` to generate the static site
into `site/`, or `task docs:open` to also open the page in your browser.

- [Zensical](https://zensical.org/) Project documentation with Markdown.
- [mkdocstrings](https://mkdocstrings.github.io/) Automatic documentation from
  sources.
