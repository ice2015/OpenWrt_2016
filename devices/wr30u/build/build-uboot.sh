#!/bin/sh
# Build the WR30U multi-layout DHCP U-Boot candidate from the locked source.
#
# This script only builds boot loader images; it performs no flash operation
# and never writes to a flash device.
set -eu

SCRIPT_DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
HELPER="$SCRIPT_DIR/uboot_lock.py"

LOCK=
SOURCE_DIR=
ARTIFACT_DIR=
CHECK_ONLY=

usage() {
	cat <<EOF
Usage: $0 --lock FILE --source-dir DIR --artifact-dir DIR [--check-only]

  --lock FILE         WR30U U-Boot source lock JSON
  --source-dir DIR    upstream checkout at the locked commit
  --artifact-dir DIR  directory that receives images, logs and report
  --check-only        validate the lock and print the build plan
EOF
}

fail() {
	printf 'Error: %s\n' "$*" >&2
	exit 1
}

while [ "$#" -gt 0 ]; do
	case "$1" in
		--lock) [ "$#" -ge 2 ] || fail "--lock requires a value"; LOCK=$2; shift 2 ;;
		--source-dir) [ "$#" -ge 2 ] || fail "--source-dir requires a value"; SOURCE_DIR=$2; shift 2 ;;
		--artifact-dir) [ "$#" -ge 2 ] || fail "--artifact-dir requires a value"; ARTIFACT_DIR=$2; shift 2 ;;
		--check-only) CHECK_ONLY=1; shift ;;
		--help) usage; exit 0 ;;
		*) fail "unknown argument: $1" ;;
	esac
done

[ -n "$LOCK" ] || fail "--lock is required"
[ -f "$LOCK" ] || fail "source lock not found: $LOCK"
command -v python3 >/dev/null 2>&1 || fail "python3 is required"

if [ -n "$CHECK_ONLY" ]; then
	python3 "$HELPER" check --lock "$LOCK"
	exit $?
fi

[ -n "$SOURCE_DIR" ] || fail "--source-dir is required"
[ -n "$ARTIFACT_DIR" ] || fail "--artifact-dir is required"
command -v git >/dev/null 2>&1 || fail "git is required"

mkdir -p "$ARTIFACT_DIR/logs" "$ARTIFACT_DIR/images"
python3 "$HELPER" check --lock "$LOCK" > "$ARTIFACT_DIR/logs/build-plan.json"
python3 "$HELPER" verify-source --lock "$LOCK" --source-dir "$SOURCE_DIR" \
	> "$ARTIFACT_DIR/logs/source-verify.log" 2>&1 || fail "source verification failed"

ACTUAL_COMMIT=$(git -C "$SOURCE_DIR" rev-parse HEAD)
LOCK_COMMIT=$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["source_commit"])' "$LOCK")
[ "$ACTUAL_COMMIT" = "$LOCK_COMMIT" ] || fail "source commit mismatch: $ACTUAL_COMMIT != $LOCK_COMMIT"

eval "$(python3 - "$LOCK" <<'PY'
import json, shlex, sys
lock = json.load(open(sys.argv[1]))
for k, v in lock["build_env"].items():
    print(f"export {k}={shlex.quote(str(v))}")
print(f"UBOOT_TREE={shlex.quote(lock['uboot_tree'])}")
PY
)"

if (cd "$SOURCE_DIR" && ./build.sh) > "$ARTIFACT_DIR/logs/build.log" 2>&1; then
	:
else
	cat "$ARTIFACT_DIR/logs/build.log" >&2
	fail "WR30U U-Boot build failed"
fi

[ -f "$SOURCE_DIR/$UBOOT_TREE/.config" ] || fail "effective U-Boot .config not found"
cp "$SOURCE_DIR/$UBOOT_TREE/.config" "$ARTIFACT_DIR/logs/uboot-final.config"
python3 "$HELPER" verify-config --lock "$LOCK" --config "$ARTIFACT_DIR/logs/uboot-final.config" \
	> "$ARTIFACT_DIR/logs/config-verify.log" 2>&1 || fail "U-Boot config gate failed"

cp "$SOURCE_DIR/output"/bl2-*.img "$ARTIFACT_DIR/images/" 2>/dev/null || true
cp "$SOURCE_DIR/output"/fip-*.bin "$ARTIFACT_DIR/images/" 2>/dev/null || true
python3 "$HELPER" verify-artifacts --lock "$LOCK" --image-dir "$ARTIFACT_DIR/images" \
	> "$ARTIFACT_DIR/logs/artifact-verify.log" 2>&1 || fail "U-Boot artifact gate failed"

(
	cd "$ARTIFACT_DIR/images"
	sha256sum ./* > SHA256SUMS
)
cp "$LOCK" "$ARTIFACT_DIR/uboot-source-lock.json"
cat "$ARTIFACT_DIR/logs/build-plan.json" > "$ARTIFACT_DIR/build-report.json"
