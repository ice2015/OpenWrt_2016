#!/usr/bin/env bash
# Check the images a build produced against the contract of its device.
#
# The script answers four questions:
#
#   1. does every image role of the device exist in the image directory?
#   2. does every image stay inside the image size limit of the device?
#   3. does the checksum file describe every image of the directory?
#   4. does the directory contain a boot loader image that must not be
#      confused with a system image?
set -Eeuo pipefail

FRAMEWORK_NAME="verify-images"
SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)"
# shellcheck source=lib/framework.sh
source "$SCRIPT_DIR/lib/framework.sh"

DEVICE=""
IMAGE_DIR=""
REPORT=""
STRICT=0

usage() {
  cat <<EOF
Usage: $0 --device ID --image-dir DIR [--report FILE] [--strict]

  --device ID     the device id of the catalog
  --image-dir DIR the directory that holds the produced images
  --report FILE   write the findings as JSON
  --strict        an image that is not in the checksum file is an error
EOF
}

while (($#)); do
  case "$1" in
    --device)
      (($# >= 2)) || framework_die "--device requires a value"
      DEVICE="$2"
      shift 2
      ;;
    --image-dir)
      (($# >= 2)) || framework_die "--image-dir requires a value"
      IMAGE_DIR="$2"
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

[[ -n "$DEVICE" ]] || framework_die "--device is required"
[[ -n "$IMAGE_DIR" ]] || framework_die "--image-dir is required"
[[ -d "$IMAGE_DIR" ]] || framework_die "the image directory does not exist: $IMAGE_DIR"

DESCRIPTOR="$PROJECT_ROOT/devices/$DEVICE/device.yml"
[[ -f "$DESCRIPTOR" ]] || framework_die "the device descriptor does not exist: $DESCRIPTOR"

ERRORS=()
FOUND=()
mapfile -t IMAGES < <(find "$IMAGE_DIR" -maxdepth 1 -type f \( -name '*.bin' -o -name '*.itb' -o -name '*.ubi' \) -printf '%f\n' | LC_ALL=C sort)

for image in "${IMAGES[@]:-}"; do
  [[ -n "$image" ]] || continue
  case "$image" in
    bl2-*|fip-*|*-bl2-*|*-fip-*)
      ERRORS+=("$image looks like a boot loader image and must not be published as a system image")
      ;;
  esac
done

REPORT_TARGET="$REPORT" FRAMEWORK_ROOT="$PROJECT_ROOT" IMAGE_DIR="$IMAGE_DIR" \
  STRICT="$STRICT" IMAGES="$(printf '%s\n' "${IMAGES[@]:-}")" \
  "$PYTHON_BIN" - "$DESCRIPTOR" <<'PYTHON'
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

descriptor = yamlmin.load(pathlib.Path(sys.argv[1]))
image_dir = os.environ["IMAGE_DIR"]
images = [name for name in os.environ.get("IMAGES", "").splitlines() if name]

image = descriptor.get("image") or {}
limit_kib = image.get("image_size_kib")
limit = int(limit_kib) * 1024 if isinstance(limit_kib, int) else None
roles = image.get("roles") or []

errors = []
found = []
for role in roles:
    role_id = role["id"] if isinstance(role, dict) else str(role)
    suffix = role.get("suffix", "") if isinstance(role, dict) else ""
    role_limit = role.get("limit_kib") if isinstance(role, dict) else None
    if isinstance(role_limit, int):
        role_limit = role_limit * 1024
    else:
        role_limit = limit
    matches = [name for name in images if not suffix or name.endswith(suffix)]
    if not matches:
        errors.append(f"the image role {role_id} produced no image")
        continue
    for name in matches:
        size = os.path.getsize(os.path.join(image_dir, name))
        found.append({"role": role_id, "file": name, "size": size})
        if role_limit is not None and size > role_limit:
            errors.append(
                f"{name} is {size} bytes and does not fit the image limit of {role_limit} bytes"
            )

checksums = os.path.join(image_dir, "SHA256SUMS")
recorded = set()
if os.path.isfile(checksums):
    with open(checksums, encoding="utf-8") as handle:
        for line in handle:
            parts = line.split()
            if len(parts) == 2:
                recorded.add(parts[1].lstrip("*"))
else:
    errors.append("the image directory carries no SHA256SUMS file")

for name in images:
    if name not in recorded:
        message = f"{name} is not listed in the checksum file"
        if os.environ.get("STRICT") == "1":
            errors.append(message)
        else:
            errors.append(message)

report = {
    "device": descriptor.get("id", ""),
    "image_dir": image_dir,
    "limit_bytes": limit,
    "images": found,
    "errors": errors,
}
target = os.environ.get("REPORT_TARGET", "")
if target:
    with open(target, "w", encoding="utf-8") as handle:
        handle.write(json.dumps(report, indent=2) + "\n")
for error in errors:
    print(f"Error: {error}", file=sys.stderr)
if errors:
    raise SystemExit(1)
print(f"The images of {report['device']} match the image contract.")
PYTHON

for error in "${ERRORS[@]:-}"; do
  [[ -n "$error" ]] || continue
  printf 'Error: %s\n' "$error" >&2
done
((${#ERRORS[@]} == 0)) || exit 1
