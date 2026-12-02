#!/usr/bin/env bash
# Shared helpers of the V2 build framework.
#
# The file is sourced, never executed. It only provides small functions with
# one job each, so that the scripts in common/scripts stay readable.

set -Eeuo pipefail

FRAMEWORK_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd -P)"
PROJECT_ROOT="$(cd -- "$FRAMEWORK_DIR/../.." && pwd -P)"
PYTHON_BIN="${PYTHON:-python3}"

framework_die() {
  local message="$1"
  local status="${2:-2}"
  printf 'Error: %s\n' "$message" >&2
  exit "$status"
}

framework_require_command() {
  command -v "$1" >/dev/null 2>&1 || framework_die "required command not found: $1"
}

framework_log() {
  printf '[%s] %s\n' "${FRAMEWORK_NAME:-framework}" "$*"
}

framework_sha256() {
  local file="$1"
  if command -v sha256sum >/dev/null 2>&1; then
    sha256sum "$file" | cut -d' ' -f1
  else
    shasum -a 256 "$file" | cut -d' ' -f1
  fi
}

# Write a SHA256SUMS file for every regular file of a directory.
framework_write_checksums() {
  local directory="$1"
  local output="$2"
  [[ -d "$directory" ]] || framework_die "not a directory: $directory"
  (
    cd "$directory"
    find . -maxdepth 1 -type f ! -name "$(basename -- "$output")" -print |
      LC_ALL=C sort |
      sed 's|^\./||' |
      while IFS= read -r name; do
        printf '%s  %s\n' "$(framework_sha256 "$name")" "$name"
      done
  ) > "$output"
}

# Print the value of a key of a Kconfig file.
framework_config_value() {
  local file="$1"
  local key="$2"
  sed -n "s/^${key}=//p" "$file" | head -n 1
}

# Return the size of a file in bytes.
framework_file_size() {
  local file="$1"
  wc -c < "$file" | tr -d ' '
}
