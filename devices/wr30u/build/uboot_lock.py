#!/usr/bin/env python3
"""Validate the WR30U U-Boot source lock, source tree, effective config, and artifacts."""

from __future__ import annotations

import argparse
import fnmatch
import json
from pathlib import Path
import re
import sys
from typing import Any, Sequence


BUILD_NOT_READY = 3
COMMIT_RE = re.compile(r"^[0-9a-f]{40}$")
EXPECTED_REPOSITORY = "https://github.com/Yuzhii0718/bl-mt798x-dhcpd"
EXPECTED_BOARD = "xiaomi_wr30u"
EXPECTED_DEFAULT_LAYOUT = "immortalwrt-112m"
EXPECTED_UBI_OFFSET = 6291456
EXPECTED_UBI_SIZE = 117440512

REQUIRED_CONFIG = {
    "CONFIG_MEDIATEK_MULTI_MTD_LAYOUT": "y",
    "CONFIG_MTK_WEB_FAILSAFE": "y",
    "CONFIG_ENV_MTD_NAME": '"Nvram"',
}
FORBIDDEN_CONFIG_PREFIXES = (
    "CONFIG_MTK_DHCPD_USE_CUSTOM_MTDPARTS=y",
    "CONFIG_MT7981_OVERCLOCK=y",
    "CONFIG_OVERCLOCK=y",
    "CONFIG_MTK_WEB_FAILSAFE_TELNETD=y",
)


def _load_lock(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def check_lock(lock: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    if lock.get("device") != "wr30u":
        errors.append(f"unexpected device: {lock.get('device')}")
    if lock.get("source_repository") != EXPECTED_REPOSITORY:
        errors.append(f"unexpected source_repository: {lock.get('source_repository')}")
    if not COMMIT_RE.match(str(lock.get("source_commit", ""))):
        errors.append("source_commit must be a 40-character SHA")
    board = lock.get("board") or {}
    if board.get("name") != EXPECTED_BOARD:
        errors.append(f"unexpected board.name: {board.get('name')}")
    layouts = lock.get("layouts") or {}
    if layouts.get("address_space") != "nmbm-logical":
        errors.append("layouts.address_space must be nmbm-logical")
    if layouts.get("mtdids") != "nmbm0=nmbm0":
        errors.append("layouts.mtdids must be nmbm0=nmbm0")
    if layouts.get("default_label") != EXPECTED_DEFAULT_LAYOUT:
        errors.append(f"layouts.default_label must be {EXPECTED_DEFAULT_LAYOUT}")
    entries = layouts.get("entries") or {}
    target = entries.get(EXPECTED_DEFAULT_LAYOUT)
    if not target:
        errors.append(f"missing layout {EXPECTED_DEFAULT_LAYOUT}")
    else:
        partitions = {p.get("label"): p for p in target.get("partitions") or []}
        ubi = partitions.get("ubi") or {}
        if ubi.get("offset") != EXPECTED_UBI_OFFSET or ubi.get("size") != EXPECTED_UBI_SIZE:
            errors.append(
                f"immortalwrt-112m ubi partition must be offset={EXPECTED_UBI_OFFSET} size={EXPECTED_UBI_SIZE}"
            )
    return errors


def _parse_dts_layouts(dts_text: str) -> dict[str, dict[str, str]]:
    layouts: dict[str, dict[str, str]] = {}
    for block in re.finditer(r"layout@\d+\s*\{(?P<body>[^{}]*)\}", dts_text, re.DOTALL):
        body = block.group("body")
        label = re.search(r'label\s*=\s*"([^"]+)"', body)
        mtdids = re.search(r'mtdids\s*=\s*"([^"]+)"', body)
        mtdparts = re.search(r'mtdparts\s*=\s*"([^"]+)"', body)
        if label and mtdids and mtdparts:
            layouts[label.group(1)] = {
                "mtdids": mtdids.group(1),
                "mtdparts": mtdparts.group(1),
            }
    return layouts


def verify_source(lock: dict[str, Any], source_dir: Path) -> list[str]:
    errors: list[str] = []
    board = lock["board"]
    atf_cfg = source_dir / lock["atf_tree"] / board["atf_defconfig"]
    uboot_cfg = source_dir / lock["uboot_tree"] / board["multi_layout_defconfig"]
    dts = source_dir / lock["uboot_tree"] / board["dts"]
    for path in (atf_cfg, uboot_cfg, dts):
        if not path.is_file():
            errors.append(f"missing required source file: {path}")
    if errors:
        return errors

    dts_layouts = _parse_dts_layouts(dts.read_text(encoding="utf-8"))
    for label in ("default", "immortalwrt-112m"):
        expected = lock["layouts"]["entries"][label]
        actual = dts_layouts.get(label)
        if actual is None:
            errors.append(f"DTS missing layout {label}")
            continue
        if actual["mtdids"] != expected["mtdids"]:
            errors.append(f"layout {label} mtdids {actual['mtdids']} != {expected['mtdids']}")
        if actual["mtdparts"] != expected["mtdparts"]:
            errors.append(f"layout {label} mtdparts {actual['mtdparts']} != {expected['mtdparts']}")
    return errors


def verify_config(config_path: Path) -> list[str]:
    text = config_path.read_text(encoding="utf-8")
    values: dict[str, str] = {}
    for line in text.splitlines():
        line = line.strip()
        if line.startswith("CONFIG_") and "=" in line:
            k, v = line.split("=", 1)
            values[k] = v
    errors: list[str] = []
    for sym, expected in REQUIRED_CONFIG.items():
        if values.get(sym) != expected:
            errors.append(f"{sym} must be {expected}, got {values.get(sym)!r}")
    for forbidden in FORBIDDEN_CONFIG_PREFIXES:
        if forbidden in text.splitlines():
            errors.append(f"forbidden config present: {forbidden}")
    return errors


def verify_artifacts(lock: dict[str, Any], image_dir: Path) -> list[str]:
    files = [p for p in sorted(image_dir.iterdir()) if p.is_file()]
    errors: list[str] = []
    for role in ("bl2", "fip"):
        spec = lock["artifacts"][role]
        matches = [p for p in files if fnmatch.fnmatch(p.name, spec["pattern"])]
        if len(matches) != 1:
            errors.append(f"expected 1 {role} image matching {spec['pattern']}, found {len(matches)}")
            continue
        size = matches[0].stat().st_size
        if size <= 0 or size > spec["max_bytes"]:
            errors.append(f"{role} image {matches[0].name} size {size} out of bounds (max {spec['max_bytes']})")
    return errors


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="cmd", required=True)
    for name in ("check", "verify-source", "verify-config", "verify-artifacts"):
        p = sub.add_parser(name)
        p.add_argument("--lock", type=Path, required=True)
        if name == "verify-source":
            p.add_argument("--source-dir", type=Path, required=True)
        elif name == "verify-config":
            p.add_argument("--config", type=Path, required=True)
        elif name == "verify-artifacts":
            p.add_argument("--image-dir", type=Path, required=True)
    args = parser.parse_args(argv)
    lock = _load_lock(args.lock)

    if args.cmd == "check":
        errors = check_lock(lock)
        if errors:
            for err in errors:
                print(f"Error: {err}", file=sys.stderr)
            return BUILD_NOT_READY
        print(json.dumps(lock, indent=2))
        return 0
    if args.cmd == "verify-source":
        errors = verify_source(lock, args.source_dir)
    elif args.cmd == "verify-config":
        errors = verify_config(args.config)
    else:
        errors = verify_artifacts(lock, args.image_dir)

    if errors:
        for err in errors:
            print(f"Error: {err}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
