#!/usr/bin/env bash
# Stable entry point: the device agnostic firmware build of the V2 framework.
#
# The real implementation lives in common/scripts/build-firmware.sh; this
# script only keeps the command path stable for the local shell and for the
# GitHub Actions workflows.
set -Eeuo pipefail
SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)"
PROJECT_ROOT="$(cd -- "$SCRIPT_DIR/.." && pwd -P)"
exec bash "$PROJECT_ROOT/common/scripts/build-firmware.sh" "$@"
