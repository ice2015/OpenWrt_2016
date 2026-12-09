#!/usr/bin/env bash
# The device agnostic firmware build of the V2 framework.
#
# The driver builds a device from a pinned source version:
#
#   1. catalog gate     the device, the source and the variant are resolved
#                        and the build is refused when a fact is missing
#   2. source           the source and its feeds are checked out at the
#                        pinned commits
#   3. patch            the device patches are applied in their order
#   4. configure        the layers are merged, make defconfig runs and the
#                        final configuration is audited
#   5. download         make download fills the source cache
#   6. compile          make builds the firmware
#   7. images           the images are collected, checked and checksummed
#   8. publish          the build report and the logs are written
#
# Every stage writes its own evidence, so a rejected build can be diagnosed
# from the logs alone. The driver never writes to a flash device and never
# touches a file outside the source, the feed and the artifact directory.
set -Eeuo pipefail

FRAMEWORK_NAME="build-firmware"
SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)"
# shellcheck source=lib/framework.sh
source "$SCRIPT_DIR/lib/framework.sh"
export FRAMEWORK_ROOT="$PROJECT_ROOT"

DEVICE=""
SOURCE_ID=""
VARIANT=""
SOURCE_DIR=""
FEED_DIR=""
ARTIFACT_DIR=""
JOBS="$(getconf _NPROCESSORS_ONLN 2>/dev/null || echo 4)"
CHECK_ONLY=0
PROBE=0
DESCRIPTOR_INPUT=""
ALLOW_PLANNED=0

usage() {
  cat <<EOF
Usage: $0 --device ID --source SOURCE_ID --variant NAME
            [--source-dir DIR] [--feed-dir DIR] [--artifact-dir DIR]
            [--jobs N] [--check-only] [--allow-planned]

  --device ID        the device id of the catalog
  --source SOURCE_ID the source version of sources/
  --variant NAME     the variant of the device descriptor
  --source-dir DIR   the working directory of the source checkout
  --feed-dir DIR     the directory that holds the feed checkouts
  --artifact-dir DIR the directory that receives images, evidence and logs
  --jobs N           the parallelism of the download and the compile stage
  --descriptor FILE  explicit candidate descriptor relative to this repository
  --probe-defconfig  stop after feeds, defconfig and final configuration gates
  --check-only       resolve the target and print the build plan, build nothing
  --allow-planned    build a device that is not verified on hardware; the
                     result stays a candidate and is never released as stable
EOF
}

while (($#)); do
  case "$1" in
    --device)
      (($# >= 2)) || framework_die "--device requires a value"
      DEVICE="$2"
      shift 2
      ;;
    --source)
      (($# >= 2)) || framework_die "--source requires a value"
      SOURCE_ID="$2"
      shift 2
      ;;
    --variant)
      (($# >= 2)) || framework_die "--variant requires a value"
      VARIANT="$2"
      shift 2
      ;;
    --source-dir)
      (($# >= 2)) || framework_die "--source-dir requires a value"
      SOURCE_DIR="$2"
      shift 2
      ;;
    --feed-dir)
      (($# >= 2)) || framework_die "--feed-dir requires a value"
      FEED_DIR="$2"
      shift 2
      ;;
    --artifact-dir)
      (($# >= 2)) || framework_die "--artifact-dir requires a value"
      ARTIFACT_DIR="$2"
      shift 2
      ;;
    --jobs)
      (($# >= 2)) || framework_die "--jobs requires a value"
      JOBS="$2"
      shift 2
      ;;
    --descriptor)
      (($# >= 2)) || framework_die "--descriptor requires a value"
      DESCRIPTOR_INPUT="$2"
      shift 2
      ;;
    --probe-defconfig)
      PROBE=1
      shift
      ;;
    --check-only)
      CHECK_ONLY=1
      shift
      ;;
    --allow-planned)
      ALLOW_PLANNED=1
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
[[ -n "$SOURCE_ID" ]] || framework_die "--source is required"
[[ -n "$VARIANT" ]] || framework_die "--variant is required"
case "$JOBS" in
  '' | *[!0-9]* | 0) framework_die "--jobs must be a positive integer" ;;
esac

framework_require_command git
framework_require_command "$PYTHON_BIN"

DESCRIPTOR="$PROJECT_ROOT/devices/$DEVICE/device.yml"
if [[ -n "$DESCRIPTOR_INPUT" ]]; then
  DESCRIPTOR="$PROJECT_ROOT/$DESCRIPTOR_INPUT"
fi
export BUILD_PROBE="$PROBE"
[[ -f "$DESCRIPTOR" ]] || framework_die "the device descriptor does not exist: $DESCRIPTOR"

# Stage 1: the catalog gate. Everything the build needs is resolved here, so
# a missing fact stops the build before a single byte is downloaded.
PLAN="$("$PYTHON_BIN" - "$DESCRIPTOR" "$SOURCE_ID" "$VARIANT" "$ALLOW_PLANNED" <<'PYTHON'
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
source_catalog = load("source_catalog", os.path.join(root, "tools", "source_catalog.py"))
device_catalog = load("device_catalog", os.path.join(root, "tools", "device_catalog.py"))
device_inputs = load("device_inputs", os.path.join(root, "common", "scripts", "device_inputs.py"))

descriptor_path, source_id, variant_id, allow_planned = sys.argv[1:5]
descriptor = pathlib.Path(descriptor_path).resolve()
if not descriptor.is_relative_to(pathlib.Path(root).resolve()):
    print("Error: descriptor escapes the repository", file=sys.stderr)
    raise SystemExit(3)
device = device_catalog.load_device(descriptor, pathlib.Path(root))

errors = []
if device.build.get("probe_only") and os.environ.get("BUILD_PROBE") != "1":
    errors.append("this candidate descriptor permits configuration probes only")
if not device.build_ready:
    errors.append(
        "the device is not ready to build: %s"
        % (device.build_blocked_reason or "no reason given")
    )
if device.status == "planned" and allow_planned != "1":
    errors.append(
        "the device is not verified on hardware; a candidate build needs --allow-planned"
    )

variants = {variant.id: variant for variant in device.variants}
variant = variants.get(variant_id)
if variant is None:
    errors.append(
        "the device has no variant %s; it has %s"
        % (variant_id, ", ".join(sorted(variants)) or "none")
    )

sources = {source.id: source for source in source_catalog.load_catalog(pathlib.Path(root))}
source = sources.get(source_id)
if source is None:
    errors.append("the source catalog has no version %s" % source_id)
elif source.status != "pinned":
    errors.append("the source %s is %s and not pinned" % (source_id, source.status))
if source is not None and device.source and device.source != source_id:
    errors.append(
        "the device %s is registered for the source %s, not for %s"
        % (device.id, device.source, source_id)
    )

if errors:
    for error in errors:
        print(f"Error: {error}", file=sys.stderr)
    raise SystemExit(3)

# The layer order of the merge: the selected package set, the common layers,
# the distribution layers, the device layers and the variant layers.
try:
    inputs = device_inputs.resolve_inputs(pathlib.Path(root), device, source)
except ValueError as error:
    print(f"Error: {error}", file=sys.stderr)
    raise SystemExit(3)

index = json.loads(
    (pathlib.Path(root) / "manifests" / "sources.json").read_text(encoding="utf-8")
)
common_layers = list(index.get("common_layers", {}).get("config_layers", []))
for entry in index.get("sources", []):
    if entry.get("id") == source_id:
        common_layers.extend(entry.get("config_layers", []))

package_fragments = []
if variant.package_set in ("base", "lite", "full"):
    package_fragments.append(
        os.path.join("configs", "common", "packages", "%s.config" % variant.package_set)
    )
    version_layer = os.path.join(
        "configs", "common", "packages", "sources", "%s.config" % source_id
    )
    if os.path.isfile(os.path.join(root, version_layer)):
        package_fragments.append(version_layer)

config_layers = list(package_fragments)
config_layers.extend(common_layers)
config_layers.extend(device.layers.get("config_layers", []))
config_layers.extend(variant.layers.get("config_layers", []))

plan = {
    "device": device.id,
    "probe_defconfig": os.environ.get("BUILD_PROBE") == "1",
    "config_contract": device.build.get("config_contract", ""),
    "image_contract": device.build.get("image_contract", ""),
    "firmware_lock": device.build.get("firmware_lock", ""),
    "device_status": device.status,
    "display_name": device.display_name,
    "source": source.id,
    "repository": source.repository,
    "revision": source.revision,
    "kernel": source.kernel,
    "feeds": inputs["feeds"],
    "input_digest": inputs["input_digest"],
    "variant": variant.id,
    "package_set": variant.package_set,
    "target": device.target,
    "subtarget": device.subtarget,
    "profile": device.profile,
    "config_layers": config_layers,
    "package_fragments": package_fragments,
    "patch_layers": device.layers.get("patch_layers", []),
    "overlay_layers": device.layers.get("overlay_layers", []),
    "feed_layers": device.layers.get("feed_layers", []),
    "image": device.image,
    "partition_contract": device.partition_contract,
    "artifact_patterns": list(device.artifact_patterns),
}
print(json.dumps(plan, indent=2))
PYTHON
)" || exit $?

if ((CHECK_ONLY == 1)); then
  printf '%s\n' "$PLAN"
  exit 0
fi

[[ -n "$SOURCE_DIR" ]] || framework_die "--source-dir is required"
[[ -n "$FEED_DIR" ]] || framework_die "--feed-dir is required"
[[ -n "$ARTIFACT_DIR" ]] || framework_die "--artifact-dir is required"

SOURCE_DIR="$("$PYTHON_BIN" -c 'import os,sys; print(os.path.abspath(sys.argv[1]))' "$SOURCE_DIR")"
FEED_DIR="$("$PYTHON_BIN" -c 'import os,sys; print(os.path.abspath(sys.argv[1]))' "$FEED_DIR")"
ARTIFACT_DIR="$("$PYTHON_BIN" -c 'import os,sys; print(os.path.abspath(sys.argv[1]))' "$ARTIFACT_DIR")"

mkdir -p "$ARTIFACT_DIR/logs" "$ARTIFACT_DIR/images"
printf '%s\n' "$PLAN" > "$ARTIFACT_DIR/logs/build-plan.json"

plan_value() {
  printf '%s' "$PLAN" | "$PYTHON_BIN" -c "import json,sys; print(json.load(sys.stdin)[\"$1\"])"
}

REPOSITORY="$(plan_value repository)"
REVISION="$(plan_value revision)"
TARGET="$(plan_value target)"
SUBTARGET="$(plan_value subtarget)"
PROFILE="$(plan_value profile)"

# Stage 2: the source and its feeds at the pinned commits.
framework_log "checking out $REVISION"
if [[ ! -d "$SOURCE_DIR/.git" ]]; then
  mkdir -p "$SOURCE_DIR"
  git -C "$SOURCE_DIR" init --quiet
  git -C "$SOURCE_DIR" remote add origin "$REPOSITORY" 2>/dev/null || true
fi
git -C "$SOURCE_DIR" fetch --depth 1 origin "$REVISION" >> "$ARTIFACT_DIR/logs/fetch.log" 2>&1 ||
  git -C "$SOURCE_DIR" fetch origin >> "$ARTIFACT_DIR/logs/fetch.log" 2>&1
git -C "$SOURCE_DIR" checkout --detach "$REVISION" >> "$ARTIFACT_DIR/logs/fetch.log" 2>&1
[[ "$(git -C "$SOURCE_DIR" rev-parse HEAD)" == "$REVISION" ]] ||
  framework_die "the source checkout is not at the pinned revision"

mkdir -p "$FEED_DIR"
: > "$SOURCE_DIR/feeds.conf"
while IFS=$'\t' read -r feed_id feed_repository feed_revision; do
  [[ -n "$feed_id" ]] || continue
  feed_path="$FEED_DIR/$feed_id"
  if [[ ! -d "$feed_path/.git" ]]; then
    git clone --filter=blob:none --no-checkout "$feed_repository" "$feed_path" \
      >> "$ARTIFACT_DIR/logs/fetch.log" 2>&1
  fi
  git -C "$feed_path" fetch --depth 1 origin "$feed_revision" >> "$ARTIFACT_DIR/logs/fetch.log" 2>&1 ||
    git -C "$feed_path" fetch origin >> "$ARTIFACT_DIR/logs/fetch.log" 2>&1
  git -C "$feed_path" checkout --detach "$feed_revision" >> "$ARTIFACT_DIR/logs/fetch.log" 2>&1
  [[ "$(git -C "$feed_path" rev-parse HEAD)" == "$feed_revision" ]] ||
    framework_die "the feed $feed_id is not at the pinned revision"
  printf 'src-link %s %s\n' "$feed_id" "$feed_path" >> "$SOURCE_DIR/feeds.conf"
done < <(printf '%s' "$PLAN" | "$PYTHON_BIN" -c '
import json, sys
for feed in json.load(sys.stdin)["feeds"]:
    print("\t".join([feed["id"], feed["repository"], feed["revision"]]))
')

# Stage 3: the device patches.
while IFS= read -r patch_dir; do
  [[ -n "$patch_dir" ]] || continue
  patch_path="$PROJECT_ROOT/$patch_dir"
  [[ -d "$patch_path" ]] || continue
  for patch in "$patch_path"/*.patch; do
    [[ -f "$patch" ]] || continue
    framework_log "applying $(basename "$patch")"
    git -C "$SOURCE_DIR" apply --check "$patch" ||
      framework_die "the patch $(basename "$patch") does not apply to the pinned source"
    git -C "$SOURCE_DIR" apply "$patch"
  done
done < <(printf '%s' "$PLAN" | "$PYTHON_BIN" -c '
import json, sys
print("\n".join(json.load(sys.stdin)["patch_layers"]))
')

# Stage 4: the configuration.
# The device descriptor is the authority for the native target, so the target
# selection is derived from it instead of being repeated in a device fragment.
TARGET_FRAGMENT="$ARTIFACT_DIR/logs/target.config"
{
  printf '# The target selection of the device descriptor.\n'
  printf 'CONFIG_TARGET_%s=y\n' "$TARGET"
  printf 'CONFIG_TARGET_%s_%s=y\n' "$TARGET" "$SUBTARGET"
  printf 'CONFIG_TARGET_%s_%s_DEVICE_%s=y\n' "$TARGET" "$SUBTARGET" "$PROFILE"
} > "$TARGET_FRAGMENT"

SEED="$ARTIFACT_DIR/logs/seed.config"
FRAGMENT_ARGS=()
while IFS= read -r fragment; do
  [[ -n "$fragment" ]] || continue
  path="$PROJECT_ROOT/$fragment"
  [[ -f "$path" ]] || framework_die "the configuration layer does not exist: $fragment"
  FRAGMENT_ARGS+=("$path")
done < <(printf '%s' "$PLAN" | "$PYTHON_BIN" -c '
import json, sys
print("\n".join(json.load(sys.stdin)["config_layers"]))
')
FRAGMENT_ARGS+=("$TARGET_FRAGMENT")
"$PYTHON_BIN" "$SCRIPT_DIR/config_merge.py" "${FRAGMENT_ARGS[@]}" --output "$SEED"

# OpenWrt package Makefiles (such as uboot-mediatek) pass PATH unquoted to
# subshells; WSL2 appends Windows paths with spaces and "(x86)", which breaks
# shell parsing unless filtered out.
PATH="$("$PYTHON_BIN" -c 'import os; print(":".join(p for p in os.environ.get("PATH", "").split(":") if p and " " not in p and "(" not in p and ")" not in p))')"
export PATH

cd "$SOURCE_DIR"
./scripts/feeds update -a > "$ARTIFACT_DIR/logs/feeds-update.log" 2>&1 ||
  framework_die "the feed update failed"
./scripts/feeds install -a -f > "$ARTIFACT_DIR/logs/feeds-install.log" 2>&1 ||
  framework_die "the feed installation failed"

# The seed is written after the feed steps: the feed scripts regenerate the
# configuration and would drop it otherwise.
cp "$SEED" "$SOURCE_DIR/.config"
make defconfig > "$ARTIFACT_DIR/logs/defconfig.log" 2>&1 ||
  framework_die "make defconfig failed"
cp "$SOURCE_DIR/.config" "$ARTIFACT_DIR/logs/final.config"

PROFILE_SYMBOL="CONFIG_TARGET_${TARGET}_${SUBTARGET}_DEVICE_${PROFILE}"
grep -qx "${PROFILE_SYMBOL}=y" "$SOURCE_DIR/.config" ||
  framework_die "the final configuration does not select $PROFILE_SYMBOL"

VERIFY_ARGS=()
while IFS= read -r fragment; do
  [[ -n "$fragment" ]] || continue
  VERIFY_ARGS+=(--fragment "$PROJECT_ROOT/$fragment")
done < <(printf '%s' "$PLAN" | "$PYTHON_BIN" -c '
import json, sys
print("\n".join(json.load(sys.stdin)["package_fragments"]))
')
if ((${#VERIFY_ARGS[@]} > 0)); then
  bash "$SCRIPT_DIR/verify-packages.sh" --config "$SOURCE_DIR/.config" "${VERIFY_ARGS[@]}" \
    --report "$ARTIFACT_DIR/logs/package-audit.json" ||
    framework_die "the final configuration does not match the package fragments"
fi

# Explicit device contract: custom package sets need the same hard gates as
# common package fragments. Never allow a probe to bypass final-config checks.
CONTRACT="$(plan_value config_contract)"
if [[ -n "$CONTRACT" ]]; then
  LOCK_PATH="$(plan_value firmware_lock)"
  "$PYTHON_BIN" "$PROJECT_ROOT/$CONTRACT" config --config "$SOURCE_DIR/.config" \
    --lock "$PROJECT_ROOT/$LOCK_PATH" --variant "$VARIANT" \
    > "$ARTIFACT_DIR/logs/device-config-audit.json" ||
    framework_die "the device final configuration gate failed"
fi

while IFS= read -r overlay; do
  [[ -n "$overlay" ]] || continue
  [[ -d "$PROJECT_ROOT/$overlay" ]] || framework_die "overlay not found: $overlay"
  mkdir -p "$SOURCE_DIR/files"
  cp -a "$PROJECT_ROOT/$overlay/." "$SOURCE_DIR/files/"
done < <(printf '%s' "$PLAN" | "$PYTHON_BIN" -c '
import json, sys
print("\n".join(json.load(sys.stdin)["overlay_layers"]))
')

if ((PROBE == 1)); then
  mkdir -p "$ARTIFACT_DIR/probe"
  cp "$SOURCE_DIR/.config" "$ARTIFACT_DIR/probe/final.config"
  cp "$ARTIFACT_DIR/logs/build-plan.json" "$ARTIFACT_DIR/probe/source-inputs.json"
  printf '{"status":"config-only-not-built","variant":"%s"}\n' "$VARIANT" > "$ARTIFACT_DIR/probe/report.json"
  exit 0
fi

# Stage 5 and 6: the download and the compile.
framework_log "downloading the sources"
make download -j "$JOBS" > "$ARTIFACT_DIR/logs/download.log" 2>&1 ||
  framework_die "the download failed"
framework_log "compiling with $JOBS jobs"
make -j "$JOBS" > "$ARTIFACT_DIR/logs/build.log" 2>&1 ||
  framework_die "the compile failed"

# Stage 7: the images.
TARGET_DIR="$SOURCE_DIR/bin/targets/$TARGET/$SUBTARGET"
[[ -d "$TARGET_DIR" ]] || framework_die "the target directory does not exist: $TARGET_DIR"
IMAGE_CONTRACT="$(plan_value image_contract)"
if [[ -n "$IMAGE_CONTRACT" ]]; then
  # Target/install also emits RAM BL2 helpers for other boards. They are not
  # this device's firmware and must never enter a candidate download bundle.
  for suffix in squashfs-factory.bin squashfs-sysupgrade.bin initramfs-kernel.bin; do
    find "$TARGET_DIR" -maxdepth 1 -type f -name "*$PROFILE-$suffix" \
      -exec cp {} "$ARTIFACT_DIR/images/" \;
  done
else
  find "$TARGET_DIR" -maxdepth 1 -type f \( -name '*.bin' -o -name '*.itb' -o -name '*.ubi' \) \
    -exec cp {} "$ARTIFACT_DIR/images/" \;
fi
framework_write_checksums "$ARTIFACT_DIR/images" "$ARTIFACT_DIR/images/SHA256SUMS"
if [[ -n "$IMAGE_CONTRACT" ]]; then
  "$PYTHON_BIN" "$PROJECT_ROOT/$IMAGE_CONTRACT" --image-dir "$ARTIFACT_DIR/images" \
    --fwtool "$SOURCE_DIR/staging_dir/host/bin/fwtool" \
    > "$ARTIFACT_DIR/logs/image-audit.json" ||
    framework_die "the device image structure gate failed"
  (cd "$ARTIFACT_DIR/images" && sha256sum -c SHA256SUMS) ||
    framework_die "image checksum verification failed"
else
  bash "$SCRIPT_DIR/verify-images.sh" --device "$DEVICE" --image-dir "$ARTIFACT_DIR/images" \
    --report "$ARTIFACT_DIR/logs/image-audit.json" ||
    framework_die "the images do not match the image contract"
fi

cp "$SOURCE_DIR/.config" "$ARTIFACT_DIR/final.config"
for info in config.buildinfo feeds.buildinfo version.buildinfo; do
  [[ ! -f "$TARGET_DIR/$info" ]] || cp "$TARGET_DIR/$info" "$ARTIFACT_DIR/$info"
done
find "$TARGET_DIR" -maxdepth 1 -name '*.manifest' -exec cp {} "$ARTIFACT_DIR/" \;
if [[ -n "$CONTRACT" ]]; then
  cp "$PROJECT_ROOT/$(plan_value firmware_lock)" "$ARTIFACT_DIR/source.lock"
fi

# Stage 8: the report.
"$PYTHON_BIN" - "$PLAN" "$ARTIFACT_DIR" <<'PYTHON'
import hashlib
import json
import os
import sys

plan = json.loads(sys.argv[1])
artifact = sys.argv[2]
images = []
for name in sorted(os.listdir(os.path.join(artifact, "images"))):
    if not name.endswith((".bin", ".itb", ".ubi")):
        continue
    path = os.path.join(artifact, "images", name)
    with open(path, "rb") as handle:
        digest = hashlib.sha256(handle.read()).hexdigest()
    images.append({"file": name, "size": os.path.getsize(path), "sha256": digest})
report = dict(plan)
report["images"] = images
report["candidate"] = plan["device_status"] != "verified"
with open(os.path.join(artifact, "build-report.json"), "w", encoding="utf-8") as handle:
    handle.write(json.dumps(report, indent=2) + "\n")
PYTHON

framework_log "the build finished; the artifacts are in $ARTIFACT_DIR"
