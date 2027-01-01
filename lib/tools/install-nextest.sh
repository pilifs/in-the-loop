#!/usr/bin/env bash
# The install command keeps its original name.
set -euo pipefail
exec bash "$(dirname "$0")/../../build/checks/install-nextest.sh" "$@"
