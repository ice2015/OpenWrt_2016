#!/usr/bin/env bash
# Check a final .config against the package fragments of the V2 catalog.
#
# The script answers three questions about a build:
#
#   1. did every symbol a fragment asks for survive into the final .config?
#   2. did a symbol a fragment excludes come back anyway?
#   3. are two mutually exclusive variants of one package enabled together?
#
# A symbol that a fragment asks for but that the final configuration does not
# know at all is reported as missing. That is the case of a package that does
# not exist in the pinned feed: the build would silently continue without it.
set -Eeuo pipefail

FRAMEWORK_NAME="verify-packages"
SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)"
# shellcheck source=lib/framework.sh
source "$SCRIPT_DIR/lib/framework.sh"

CONFIG=""
FRAGMENTS=()
REPORT=""
STRICT=0

usage() {
  cat <<EOF
Usage: $0 --config FILE --fragment FILE [--fragment FILE ...] [--report FILE] [--strict]

  --config FILE   the final .config of the build
  --fragment FILE a package fragment the device variant selected
  --report FILE   write the findings as JSON
  --strict        a requested but unknown symbol is an error, not a warning
EOF
}

while (($#)); do
  case "$1" in
    --config)
      (($# >= 2)) || framework_die "--config requires a value"
      CONFIG="$2"
      shift 2
      ;;
    --fragment)
      (($# >= 2)) || framework_die "--fragment requires a value"
      FRAGMENTS+=("$2")
      shift 2
      ;;
    --report)
      (($# >= 2)) || framework_die "--report requires a value"
      REPORT="$2"
      shift 2
      ;;
    --strict)
      STRICT=1
      shift
      ;;
    --help)
      usage
      exit 0
      ;;
    *)
      framework_die "unknown argument: $1"
      ;;
  esac
done

[[ -n "$CONFIG" ]] || framework_die "--config is required"
[[ -f "$CONFIG" ]] || framework_die "the configuration does not exist: $CONFIG"
((${#FRAGMENTS[@]} > 0)) || framework_die "at least one --fragment is required"
for fragment in "${FRAGMENTS[@]}"; do
  [[ -f "$fragment" ]] || framework_die "the fragment does not exist: $fragment"
done

# The final configuration: every symbol it knows, with its state.
declare -A STATE=()
while IFS= read -r line; do
  case "$line" in
    "CONFIG_"*)
      key="${line%%=*}"
      value="${line#*=}"
      [[ "$value" == "y" || "$value" == "m" ]] && STATE["$key"]="enabled"
      ;;
    "# CONFIG_"*" is not set")
      key="${line#\# }"
      key="${key%% is not set}"
      [[ -n "${STATE[$key]:-}" ]] || STATE["$key"]="disabled"
      ;;
  esac
done < "$CONFIG"

REQUESTED=()
FORBIDDEN=()
for fragment in "${FRAGMENTS[@]}"; do
  while IFS= read -r line; do
    case "$line" in
      "CONFIG_"*=y)
        REQUESTED+=("${line%%=*}")
        ;;
      "# CONFIG_"*" is not set")
        key="${line#\# }"
        FORBIDDEN+=("${key%% is not set}")
        ;;
    esac
  done < "$fragment"
done

ERRORS=()
WARNINGS=()
MISSING=()
for symbol in "${REQUESTED[@]}"; do
  state="${STATE[$symbol]:-absent}"
  case "$state" in
    enabled) ;;
    disabled)
      ERRORS+=("$symbol was requested but the final configuration disables it")
      ;;
    *)
      MISSING+=("$symbol")
      ;;
  esac
done

for symbol in "${FORBIDDEN[@]}"; do
  state="${STATE[$symbol]:-absent}"
  if [[ "$state" == "enabled" ]]; then
    ERRORS+=("$symbol was excluded but the final configuration enables it")
  fi
done

# Two variants of one package install the same file and cannot be together.
check_exclusive() {
  local first="$1"
  local second="$2"
  local reason="$3"
  if [[ "${STATE[CONFIG_PACKAGE_$first]:-}" == "enabled" &&
    "${STATE[CONFIG_PACKAGE_$second]:-}" == "enabled" ]]; then
    ERRORS+=("CONFIG_PACKAGE_$first and CONFIG_PACKAGE_$second are both enabled: $reason")
  fi
}

check_exclusive dnsmasq dnsmasq-full "both install the same /usr/sbin/dnsmasq"
check_exclusive tcpdump tcpdump-mini "both install the same /usr/bin/tcpdump"
check_exclusive luci-app-docker luci-app-dockerman "two container managers write the same rules"
check_exclusive luci-app-homeproxy luci-app-openclash "two transparent proxy managers write the same rules"
check_exclusive luci-app-homeproxy luci-app-passwall "two transparent proxy managers write the same rules"
check_exclusive luci-app-openclash luci-app-passwall "two transparent proxy managers write the same rules"

if ((${#MISSING[@]} > 0)); then
  for symbol in "${MISSING[@]}"; do
    WARNINGS+=("$symbol was requested but the final configuration does not know it")
  done
fi

if [[ -n "$REPORT" ]]; then
  REPORT_TARGET="$REPORT" \
  REPORT_CONFIG="$CONFIG" \
  REPORT_FRAGMENTS="$(printf '%s\n' "${FRAGMENTS[@]}")" \
  REPORT_REQUESTED="$(printf '%s\n' "${REQUESTED[@]:-}")" \
  REPORT_MISSING="$(printf '%s\n' "${MISSING[@]:-}")" \
  REPORT_ERRORS="$(printf '%s\n' "${ERRORS[@]:-}")" \
  REPORT_WARNINGS="$(printf '%s\n' "${WARNINGS[@]:-}")" \
    "$PYTHON_BIN" - <<'PYTHON'
import json
import os


def lines(name):
    raw = os.environ.get(name, "")
    return [line for line in raw.splitlines() if line]


report = {
    "config": os.environ.get("REPORT_CONFIG", ""),
    "fragments": lines("REPORT_FRAGMENTS"),
    "requested": sorted(set(lines("REPORT_REQUESTED"))),
    "missing": sorted(set(lines("REPORT_MISSING"))),
    "errors": lines("REPORT_ERRORS"),
    "warnings": lines("REPORT_WARNINGS"),
}
with open(os.environ["REPORT_TARGET"], "w", encoding="utf-8") as handle:
    handle.write(json.dumps(report, indent=2) + "\n")
PYTHON
fi

for warning in "${WARNINGS[@]:-}"; do
  [[ -n "$warning" ]] || continue
  printf 'Warning: %s\n' "$warning" >&2
done
for error in "${ERRORS[@]:-}"; do
  [[ -n "$error" ]] || continue
  printf 'Error: %s\n' "$error" >&2
done

if ((${#ERRORS[@]} > 0)); then
  exit 1
fi
if ((STRICT == 1 && ${#MISSING[@]} > 0)); then
  exit 1
fi
printf 'The final configuration matches the requested package fragments.\n'
