#!/usr/bin/env bash
# Stable entry point: check a partition table against the contract of a device.
set -Eeuo pipefail
SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)"
PROJECT_ROOT="$(cd -- "$SCRIPT_DIR/.." && pwd -P)"
exec bash "$PROJECT_ROOT/common/scripts/verify-partitions.sh" "$@"
