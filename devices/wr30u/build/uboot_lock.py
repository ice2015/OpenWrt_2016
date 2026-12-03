#!/usr/bin/env python3
"""Validate the WR30U U-Boot source lock, source tree, patches, config, and artifacts."""

from __future__ import annotations

import argparse
import fnmatch
import hashlib
import json
from pathlib import Path
import re
import struct
import subprocess
import sys
from typing import Any, Sequence


BUILD_NOT_READY = 3
COMMIT_RE = re.compile(r"^[0-9a-f]{40}$")
SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
OVERCLOCK_RE = re.compile(r"(OVERCLOCK|^CONFIG_MT7981_.*_FREQ_)")
MTDPART_ENTRY_RE = re.compile(r"^(\d+[kKmMgG]?)\(([^)]+)\)$")
SIZE_SUFFIXES = {"k": 1024, "m": 1024 * 1024, "g": 1024 * 1024 * 1024}

EXPECTED_REPOSITORY = "https://github.com/Yuzhii0718/bl-mt798x-dhcpd"
EXPECTED_BOARD = "xiaomi_wr30u"
EXPECTED_DEFAULT_LAYOUT = "immortalwrt-112m"
EXPECTED_UBI_OFFSET = 6291456
EXPECTED_UBI_SIZE = 117440512

TOC_HEADER_NAME = 0xAA640001
TOC_HEADER = struct.Struct("<IIQ")
TOC_ENTRY = struct.Struct("<16sQQQ")
BL31_UUID = bytes.fromhex("47d4086d4cfe98469b952950cbbd5a00")
BL33_UUID = bytes.fromhex("d6d0eea7fcead54b97829934f234b6e4")
SPIM_NAND_HEADER = b"SPINAND!"
BL2_HEADER_SIZE = 16
UBOOT_MARKER = b"U-Boot "

REQUIRED_CONFIG = {
    "CONFIG_TARGET_MT7981": "y",
    "CONFIG_DEFAULT_DEVICE_TREE": '"mt7981-xiaomi-wr30u"',
    "CONFIG_MTK_DHCPD": "y",
    "CONFIG_MTK_WEB_FAILSAFE": "y",
    "CONFIG_MEDIATEK_MULTI_MTD_LAYOUT": "y",
    "CONFIG_MTK_FIXED_MTD_MTDPARTS": "y",
    "CONFIG_ENABLE_NAND_NMBM": "y",
    "CONFIG_MTK_DEFAULT_MTD_LAYOUT": '"immortalwrt-112m"',
    "CONFIG_ENV_MTD_NAME": '"Nvram"',
}

FORBIDDEN_CONFIG_SYMBOLS = (
    "CONFIG_MTK_TELNETD",
    "CONFIG_WEBUI_FAILSAFE_CONSOLE",
    "CONFIG_WEBUI_FAILSAFE_ENV",
    "CONFIG_WEBUI_FAILSAFE_ENV_CUSTOM_ENV",
    "CONFIG_MTDPARTS_DEFAULT",
)


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _load_lock(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def _parse_size(text: str) -> int:
    text = text.strip()
    suffix = text[-1].lower()
    if suffix in SIZE_SUFFIXES:
        return int(text[:-1]) * SIZE_SUFFIXES[suffix]
    return int(text)


def _parse_mtdparts(mtdparts: str) -> tuple[str, list[dict[str, Any]]]:
    device, _, remainder = str(mtdparts).partition(":")
    if not remainder:
        raise ValueError(f"mtdparts has no partitions: {mtdparts!r}")
    partitions: list[dict[str, Any]] = []
    offset = 0
    for item in remainder.split(","):
        match = MTDPART_ENTRY_RE.match(item.strip())
        if not match:
            raise ValueError(f"invalid mtdparts entry {item!r} in {mtdparts!r}")
        size = _parse_size(match.group(1))
        partitions.append({"label": match.group(2), "offset": offset, "size": size})
        offset += size
    return device.strip(), partitions


def check_lock(lock: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    if lock.get("schema") != 2:
        errors.append(f"unexpected schema: {lock.get('schema')}")
    if lock.get("device") != "wr30u":
        errors.append(f"unexpected device: {lock.get('device')}")
    if lock.get("source_repository") != EXPECTED_REPOSITORY:
        errors.append(f"unexpected source_repository: {lock.get('source_repository')}")
    if not COMMIT_RE.match(str(lock.get("source_commit", ""))):
        errors.append("source_commit must be a 40-character SHA")
    if lock.get("atf_tree") != "atf-20240117-bacca82a8":
        errors.append(f"unexpected atf_tree: {lock.get('atf_tree')}")
    if lock.get("uboot_tree") != "uboot-mtk-20250711":
        errors.append(f"unexpected uboot_tree: {lock.get('uboot_tree')}")
    if lock.get("version") != "SP1":
        errors.append(f"unexpected version: {lock.get('version')}")

    patches = lock.get("patches")
    if not isinstance(patches, list) or not patches:
        errors.append("patches must list at least one device patch")
    else:
        for patch in patches:
            if not isinstance(patch, dict) or not patch.get("path"):
                errors.append("each patch entry must declare a path")
            elif not SHA256_RE.match(str(patch.get("sha256", ""))):
                errors.append(f"patch {patch.get('path')} must declare a 64-hex sha256")

    overrides = lock.get("defconfig_overrides") or []
    if 'CONFIG_MTK_DEFAULT_MTD_LAYOUT="immortalwrt-112m"' not in overrides:
        errors.append('defconfig_overrides must set CONFIG_MTK_DEFAULT_MTD_LAYOUT="immortalwrt-112m"')
    if "# CONFIG_MTK_TELNETD is not set" not in overrides:
        errors.append("defconfig_overrides must disable CONFIG_MTK_TELNETD")

    board = lock.get("board") or {}
    if board.get("name") != EXPECTED_BOARD:
        errors.append(f"unexpected board.name: {board.get('name')}")
    if board.get("soc") != "mt7981":
        errors.append(f"unexpected board.soc: {board.get('soc')}")
    for key in ("atf_defconfig", "defconfig", "multi_layout_defconfig", "dts"):
        if not board.get(key):
            errors.append(f"board.{key} is required")

    build_env = lock.get("build_env") or {}
    for key, expected in (
        ("SOC", "mt7981"),
        ("BOARD", EXPECTED_BOARD),
        ("VERSION", "SP1"),
        ("MULTI_LAYOUT", "1"),
        ("FIXED_MTDPARTS", "1"),
        ("TELNETD", "0"),
    ):
        if str(build_env.get(key, "")) != expected:
            errors.append(f"build_env.{key} must be {expected!r}, got {build_env.get(key)!r}")

    layouts = lock.get("layouts") or {}
    if layouts.get("address_space") != "nmbm-logical":
        errors.append("layouts.address_space must be nmbm-logical")
    if layouts.get("mtdids") != "nmbm0=nmbm0":
        errors.append("layouts.mtdids must be nmbm0=nmbm0")
    if layouts.get("default_label") != EXPECTED_DEFAULT_LAYOUT:
        errors.append(f"layouts.default_label must be {EXPECTED_DEFAULT_LAYOUT}")

    entries = layouts.get("entries") or {}
    for label in ("default", EXPECTED_DEFAULT_LAYOUT):
        entry = entries.get(label)
        if not isinstance(entry, dict):
            errors.append(f"missing layout {label}")
            continue
        if entry.get("mtdids") != "nmbm0=nmbm0":
            errors.append(f"layout {label} mtdids must be nmbm0=nmbm0")
        try:
            dev, expected_parts = _parse_mtdparts(entry.get("mtdparts", ""))
            if dev != "nmbm0":
                errors.append(f"layout {label} mtdparts device must be nmbm0")
            if entry.get("partitions") != expected_parts:
                errors.append(f"layout {label} partitions do not match mtdparts")
        except ValueError as exc:
            errors.append(str(exc))

    target = entries.get(EXPECTED_DEFAULT_LAYOUT) or {}
    partitions = {p.get("label"): p for p in target.get("partitions") or []}
    ubi = partitions.get("ubi") or {}
    if ubi.get("offset") != EXPECTED_UBI_OFFSET or ubi.get("size") != EXPECTED_UBI_SIZE:
        errors.append(
            f"immortalwrt-112m ubi partition must be offset={EXPECTED_UBI_OFFSET} size={EXPECTED_UBI_SIZE}"
        )

    artifacts = lock.get("artifacts") or {}
    for role, limit in (("bl2", 1048576), ("fip", 2097152)):
        spec = artifacts.get(role) or {}
        if not spec.get("pattern"):
            errors.append(f"artifacts.{role}.pattern is required")
        max_bytes = spec.get("max_bytes")
        if not isinstance(max_bytes, int) or max_bytes <= 0 or max_bytes > limit:
            errors.append(f"artifacts.{role}.max_bytes must be within 1..{limit}")

    return errors


def _strip_dts_comments(text: str) -> str:
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.DOTALL)
    text = re.sub(r"//[^\n]*", "", text)
    return text


def _extract_braced_block(text: str, name: str) -> str | None:
    match = re.search(rf"\b{re.escape(name)}\s*\{{", text)
    if not match:
        return None
    depth = 1
    pos = match.end()
    while pos < len(text) and depth > 0:
        if text[pos] == "{":
            depth += 1
        elif text[pos] == "}":
            depth -= 1
        pos += 1
    return text[match.end() : pos - 1] if depth == 0 else None


def _parse_dts_layouts(dts_text: str) -> dict[str, dict[str, str]]:
    clean = _strip_dts_comments(dts_text)
    scope = _extract_braced_block(clean, "mtd-layout")
    if scope is None:
        return {}
    layouts: dict[str, dict[str, str]] = {}
    for block in re.finditer(r"layout@[0-9a-fA-F]+\s*\{(?P<body>[^{}]*)\}", scope, re.DOTALL):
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
    errors = check_lock(lock)
    if errors:
        return errors
    board = lock["board"]
    atf_cfg = source_dir / lock["atf_tree"] / board["atf_defconfig"]
    uboot_cfg = source_dir / lock["uboot_tree"] / board["multi_layout_defconfig"]
    dts = source_dir / lock["uboot_tree"] / board["dts"]
    for path in (atf_cfg, uboot_cfg, dts):
        if not path.is_file():
            errors.append(f"missing required source file: {path}")
    if errors:
        return errors

    cfg_text = uboot_cfg.read_text(encoding="utf-8")
    if "CONFIG_MEDIATEK_MULTI_MTD_LAYOUT=y" not in cfg_text.splitlines():
        errors.append("multi_layout_defconfig missing CONFIG_MEDIATEK_MULTI_MTD_LAYOUT=y")

    dts_layouts = _parse_dts_layouts(dts.read_text(encoding="utf-8"))
    for label in ("default", EXPECTED_DEFAULT_LAYOUT):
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


def verify_patches(
    lock: dict[str, Any], repo_root: Path, source_dir: Path | None = None
) -> list[str]:
    errors = check_lock(lock)
    if errors:
        return errors
    for patch in lock.get("patches") or []:
        patch_path = repo_root / patch["path"]
        if not patch_path.is_file():
            errors.append(f"missing patch file: {patch_path}")
            continue
        actual_sha = _sha256_file(patch_path)
        if actual_sha != patch["sha256"]:
            errors.append(f"patch sha256 mismatch for {patch['path']}: {actual_sha} != {patch['sha256']}")
            continue
        patch_text = patch_path.read_text(encoding="utf-8")
        if "CONFIG_MTK_DEFAULT_MTD_LAYOUT" not in patch_text or "mtd_layout.c" not in patch_text:
            errors.append(f"patch {patch['path']} must wire CONFIG_MTK_DEFAULT_MTD_LAYOUT in mtd_layout.c")
        if source_dir is not None:
            res = subprocess.run(
                ["git", "-C", str(source_dir), "apply", "--check", str(patch_path)],
                capture_output=True,
                text=True,
                check=False,
            )
            if res.returncode != 0:
                errors.append(f"patch {patch['path']} does not apply cleanly: {res.stderr.strip()}")
    return errors


def apply_defconfig_overrides(lock: dict[str, Any], source_dir: Path) -> None:
    defconfig_path = source_dir / lock["uboot_tree"] / lock["board"]["multi_layout_defconfig"]
    lines = defconfig_path.read_text(encoding="utf-8").splitlines()
    overrides = lock.get("defconfig_overrides") or []
    override_syms: set[str] = set()
    for entry in overrides:
        if entry.startswith("CONFIG_") and "=" in entry:
            override_syms.add(entry.split("=", 1)[0])
        elif entry.startswith("# CONFIG_") and entry.endswith(" is not set"):
            override_syms.add(entry[2 : -len(" is not set")])

    kept: list[str] = []
    for line in lines:
        stripped = line.strip()
        sym = None
        if stripped.startswith("CONFIG_") and "=" in stripped:
            sym = stripped.split("=", 1)[0]
        elif stripped.startswith("# CONFIG_") and stripped.endswith(" is not set"):
            sym = stripped[2 : -len(" is not set")]
        if sym in override_syms:
            continue
        kept.append(line)
    kept.extend(overrides)
    defconfig_path.write_text("\n".join(kept) + "\n", encoding="utf-8")


def _parse_config(text: str) -> dict[str, str | None]:
    values: dict[str, str | None] = {}
    for raw in text.splitlines():
        line = raw.strip()
        if line.startswith("CONFIG_") and "=" in line:
            k, v = line.split("=", 1)
            values[k] = v
        elif line.startswith("# CONFIG_") and line.endswith(" is not set"):
            k = line[2 : -len(" is not set")]
            values[k] = None
    return values


def verify_config(config_path: Path, lock: dict[str, Any] | None = None) -> list[str]:
    values = _parse_config(config_path.read_text(encoding="utf-8"))
    errors: list[str] = []
    for sym, expected in REQUIRED_CONFIG.items():
        if values.get(sym) != expected:
            errors.append(f"{sym} must be {expected}, got {values.get(sym)!r}")
    for sym in FORBIDDEN_CONFIG_SYMBOLS:
        if values.get(sym) is not None:
            errors.append(f"forbidden config enabled: {sym}={values[sym]}")
    for sym, val in sorted(values.items()):
        if val is not None and OVERCLOCK_RE.search(sym):
            errors.append(f"forbidden overclock/frequency config enabled: {sym}={val}")
    return errors


def _inspect_bl2(path: Path, max_bytes: int) -> dict[str, Any]:
    data = path.read_bytes()
    if len(data) <= 0 or len(data) > max_bytes:
        raise ValueError(f"bl2 image {path.name} size {len(data)} out of bounds (max {max_bytes})")
    if len(data) < BL2_HEADER_SIZE or data[: len(SPIM_NAND_HEADER)] != SPIM_NAND_HEADER:
        raise ValueError(f"bl2 image {path.name} missing SPINAND! header")
    return {"file": path.name, "size": len(data), "sha256": _sha256_file(path)}


def _inspect_fip(path: Path, max_bytes: int) -> dict[str, Any]:
    data = path.read_bytes()
    if len(data) <= 0 or len(data) > max_bytes:
        raise ValueError(f"fip image {path.name} size {len(data)} out of bounds (max {max_bytes})")
    if len(data) < TOC_HEADER.size:
        raise ValueError(f"fip image {path.name} too short for ATF TOC header")
    name, _serial, _flags = TOC_HEADER.unpack_from(data, 0)
    if name != TOC_HEADER_NAME:
        raise ValueError(f"fip image {path.name} missing ATF TOC header 0xAA640001")
    offset = TOC_HEADER.size
    terminated = False
    has_bl31 = False
    has_bl33_uboot = False
    while offset + TOC_ENTRY.size <= len(data):
        uuid, entry_offset, size, _eflags = TOC_ENTRY.unpack_from(data, offset)
        offset += TOC_ENTRY.size
        if uuid == b"\x00" * 16:
            terminated = True
            break
        if size == 0 or entry_offset + size > len(data):
            raise ValueError(f"fip image {path.name} has invalid TOC entry")
        if uuid == BL31_UUID:
            has_bl31 = True
        elif uuid == BL33_UUID:
            if UBOOT_MARKER not in data[entry_offset : entry_offset + size]:
                raise ValueError(f"fip image {path.name} BL33 entry missing U-Boot marker")
            has_bl33_uboot = True
    if not terminated or not has_bl31 or not has_bl33_uboot:
        raise ValueError(f"fip image {path.name} missing terminated BL31+BL33 TOC")
    return {"file": path.name, "size": len(data), "sha256": _sha256_file(path)}


def verify_artifacts(lock: dict[str, Any], image_dir: Path) -> tuple[list[str], dict[str, Any]]:
    files = [p for p in sorted(image_dir.iterdir()) if p.is_file()]
    errors: list[str] = []
    meta: dict[str, Any] = {}
    for role, inspector in (("bl2", _inspect_bl2), ("fip", _inspect_fip)):
        spec = lock["artifacts"][role]
        matches = [p for p in files if fnmatch.fnmatch(p.name, spec["pattern"])]
        if len(matches) != 1:
            errors.append(f"expected 1 {role} image matching {spec['pattern']}, found {len(matches)}")
            continue
        try:
            meta[role] = inspector(matches[0], spec["max_bytes"])
        except ValueError as exc:
            errors.append(str(exc))
    return errors, meta


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="cmd", required=True)
    for name in ("check", "verify-source", "verify-patches", "apply-overrides", "verify-config", "verify-artifacts", "publish"):
        p = sub.add_parser(name)
        p.add_argument("--lock", type=Path, required=True)
        if name in ("verify-source", "apply-overrides"):
            p.add_argument("--source-dir", type=Path, required=True)
        elif name == "verify-patches":
            p.add_argument("--repo-root", type=Path, required=True)
            p.add_argument("--source-dir", type=Path)
        elif name == "verify-config":
            p.add_argument("--config", type=Path, required=True)
        elif name == "verify-artifacts":
            p.add_argument("--image-dir", type=Path, required=True)
        elif name == "publish":
            p.add_argument("--artifact-dir", type=Path, required=True)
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
    elif args.cmd == "verify-patches":
        errors = verify_patches(lock, args.repo_root, args.source_dir)
    elif args.cmd == "apply-overrides":
        apply_defconfig_overrides(lock, args.source_dir)
        return 0
    elif args.cmd == "verify-config":
        errors = verify_config(args.config, lock)
    elif args.cmd == "verify-artifacts":
        errors, meta = verify_artifacts(lock, args.image_dir)
        if not errors:
            print(json.dumps(meta, indent=2))
            return 0
    elif args.cmd == "publish":
        images_dir = args.artifact_dir / "images"
        errors, meta = verify_artifacts(lock, images_dir)
        if not errors:
            checksums = [
                f"{meta[role]['sha256']}  {meta[role]['file']}"
                for role in ("bl2", "fip")
            ]
            (images_dir / "SHA256SUMS").write_text("\n".join(checksums) + "\n", encoding="utf-8")
            report = {
                "device": lock["device"],
                "status": "candidate",
                "source_repository": lock["source_repository"],
                "source_commit": lock["source_commit"],
                "version": lock["version"],
                "default_layout": lock["layouts"]["default_label"],
                "dts_alignment_status": lock.get("dts_alignment_status", "UNRESOLVED"),
                "artifacts": meta,
            }
            (args.artifact_dir / "build-report.json").write_text(
                json.dumps(report, indent=2) + "\n", encoding="utf-8"
            )
            return 0
    else:
        errors = [f"unknown command: {args.cmd}"]

    if errors:
        for err in errors:
            print(f"Error: {err}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
