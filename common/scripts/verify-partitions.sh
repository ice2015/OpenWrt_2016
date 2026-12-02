#!/usr/bin/env bash
# Check the partition table of a build against the contract of its device.
#
# The contract lives in the device descriptor. The table is read from a device
# tree or from an mtdparts file. Both sides are turned into the same list of
# (label, offset, size) tuples in bytes and compared exactly: a layout that
# differs in one partition is a different layout, not a similar one.
set -Eeuo pipefail

FRAMEWORK_NAME="verify-partitions"
SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)"
# shellcheck source=lib/framework.sh
source "$SCRIPT_DIR/lib/framework.sh"

DEVICE=""
TABLE=""
REPORT=""

usage() {
  cat <<EOF
Usage: $0 --device ID (--table FILE | --device-tree FILE) [--report FILE]

  --device ID        the device id of the catalog
  --table FILE       an mtdparts string file to compare with the contract
  --device-tree FILE a device tree whose partition table is compared
  --report FILE      write the comparison as JSON
EOF
}

while (($#)); do
  case "$1" in
    --device)
      (($# >= 2)) || framework_die "--device requires a value"
      DEVICE="$2"
      shift 2
      ;;
    --table)
      (($# >= 2)) || framework_die "--table requires a value"
      TABLE="$2"
      shift 2
      ;;
    --device-tree)
      (($# >= 2)) || framework_die "--device-tree requires a value"
      TABLE="$2"
      shift 2
      ;;
    --report)
      (($# >= 2)) || framework_die "--report requires a value"
      REPORT="$2"
      shift 2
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

[[ -n "$DEVICE" ]] || framework_die "--device is required"
[[ -n "$TABLE" ]] || framework_die "one of --table or --device-tree is required"
[[ -f "$TABLE" ]] || framework_die "the table does not exist: $TABLE"

DESCRIPTOR="$PROJECT_ROOT/devices/$DEVICE/device.yml"
[[ -f "$DESCRIPTOR" ]] || framework_die "the device descriptor does not exist: $DESCRIPTOR"

REPORT_TARGET="$REPORT" FRAMEWORK_ROOT="$PROJECT_ROOT" \
  "$PYTHON_BIN" - "$DESCRIPTOR" "$TABLE" <<'PYTHON'
import importlib.util
import json
import os
import pathlib
import sys


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


root = os.environ["FRAMEWORK_ROOT"]
yamlmin = load("yamlmin", os.path.join(root, "tools", "yamlmin.py"))
partition_contract = load(
    "partition_contract", os.path.join(root, "common", "scripts", "partition_contract.py")
)

descriptor_path, table_path = sys.argv[1], sys.argv[2]
descriptor = yamlmin.load(pathlib.Path(descriptor_path))
expected = partition_contract.contract_from_descriptor(descriptor)
actual = partition_contract.read_table(table_path)
errors = partition_contract.compare(expected, actual)
report = {
    "device": descriptor.get("id", ""),
    "descriptor": descriptor_path,
    "table": table_path,
    "expected": [partition.as_tuple() for partition in expected],
    "actual": [partition.as_tuple() for partition in actual],
    "errors": errors,
}
target = os.environ.get("REPORT_TARGET", "")
if target:
    with open(target, "w", encoding="utf-8") as handle:
        handle.write(json.dumps(report, indent=2) + "\n")
if errors:
    for error in errors:
        print(f"Error: {error}", file=sys.stderr)
    raise SystemExit(1)
print(f"The partition table matches the contract of {report['device']}.")
PYTHON
