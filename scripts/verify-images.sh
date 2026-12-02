#!/usr/bin/env bash
# Stable entry point: check the images of a build against the image contract.
set -Eeuo pipefail
SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)"
PROJECT_ROOT="$(cd -- "$SCRIPT_DIR/.." && pwd -P)"
exec bash "$PROJECT_ROOT/common/scripts/verify-images.sh" "$@"
