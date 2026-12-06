#!/usr/bin/env bash

# SPDX-FileCopyrightText: 2024 Roy Wright
# SPDX-FileCopyrightText: 2026 Roy Wright
#
# SPDX-License-Identifier: MIT

# this script will extract the python versions from .python-versions,
# running mypy for each version.  It fails if mypy fails for any version.

SCRIPT_DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" &> /dev/null && pwd )"

status=0
while read -r p; do
  ver=$(echo "$p" | grep -Eo "^[0-9]+\.[0-9]+")
  echo "mypy --strict --ignore-missing-imports --python-version=${ver} src/ tests/"
  mypy --strict --ignore-missing-imports --python-version="${ver}" src/ tests/ || status=1
done < "${SCRIPT_DIR}/../.python-versions"
exit "${status}"
