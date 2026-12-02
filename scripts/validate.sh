#!/usr/bin/env bash
set -Eeuo pipefail
SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)"
# shellcheck source=lib/common.sh
source "$SCRIPT_DIR/lib/common.sh"

if [[ "${1:-}" == "--help" ]]; then
  printf 'Usage: %s [--help]\n' "$(basename "$0")"
  exit 0
fi
(($# == 0)) || die "unexpected argument: $1"

# The manifest catalog joins the source versions and the device descriptors.
# Validating the three parts separately keeps the failure message precise.
"$PYTHON_BIN" "$PROJECT_ROOT/tools/source_catalog.py" --root "$PROJECT_ROOT" validate
"$PYTHON_BIN" "$PROJECT_ROOT/tools/device_catalog.py" --root "$PROJECT_ROOT" validate
manifest validate
