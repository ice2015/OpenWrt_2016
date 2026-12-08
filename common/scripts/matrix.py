#!/usr/bin/env python3
"""Render the build matrix of the V2 catalog for a GitHub Actions workflow.

The matrix is derived from the catalogs, not from a list that is written twice:
the workflow asks for a device, a source version, a variant and a target, and
this script answers with the job specifications that the catalog describes.

The script prints a JSON object with an ``include`` list, the shape the
``strategy.matrix`` of a workflow expects.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
from pathlib import Path
import sys
from typing import Any, Sequence


ROOT = Path(__file__).resolve().parents[2]


def load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


yamlmin = load("yamlmin", ROOT / "tools" / "yamlmin.py")
source_catalog = load("source_catalog", ROOT / "tools" / "source_catalog.py")
device_catalog = load("device_catalog", ROOT / "tools" / "device_catalog.py")
device_inputs = load("device_inputs", ROOT / "common" / "scripts" / "device_inputs.py")


TARGETS = ("firmware", "uboot", "firmware-and-uboot")


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--device", default="")
    parser.add_argument("--source", default="")
    parser.add_argument("--variant", default="")
    parser.add_argument("--target", default="firmware", choices=TARGETS)
    parser.add_argument("--allow-planned", action="store_true")
    parser.add_argument("--list", action="store_true", help="list the selectable values")
    return parser


def selectable(root: Path) -> dict[str, Any]:
    """Return the values the workflow may offer."""
    sources = source_catalog.load_catalog(root)
    devices = device_catalog.load_catalog(root)
    return {
        "devices": [
            {
                "id": device.id,
                "display_name": device.display_name,
                "status": device.status,
                "build_ready": device.build_ready,
                "variants": [variant.id for variant in device.variants],
                "sources": [source.id for source in sources if source.id == device.source],
            }
            for device in devices
        ],
        "sources": [
            {
                "id": source.id,
                "display_name": source.display_name,
                "status": source.status,
                "kernel": source.kernel,
                "revision": source.revision,
            }
            for source in sources
        ],
    }


def build_matrix(args: argparse.Namespace) -> dict[str, Any]:
    root = args.root.resolve()
    sources = {source.id: source for source in source_catalog.load_catalog(root)}
    devices = {device.id: device for device in device_catalog.load_catalog(root)}

    device = devices.get(args.device)
    if device is None:
        raise SystemExit(f"unknown device: {args.device}")
    source = sources.get(args.source)
    if source is None:
        raise SystemExit(f"unknown source version: {args.source}")
    if source.status != "pinned":
        raise SystemExit(f"the source {source.id} is {source.status} and not pinned")
    if device.source != source.id:
        raise SystemExit(
            f"the device {device.id} is registered for the source {device.source}, "
            f"not for {source.id}"
        )
    if not device.build_ready:
        raise SystemExit(
            f"the device {device.id} is not ready to build: {device.build_blocked_reason}"
        )
    if device.status == "planned" and not args.allow_planned:
        raise SystemExit(
            f"the device {device.id} is not verified on hardware; "
            "a candidate build needs --allow-planned"
        )
    variants = {variant.id: variant for variant in device.variants}
    variant = variants.get(args.variant)
    if variant is None:
        raise SystemExit(
            f"the device {device.id} has no variant {args.variant}; "
            f"it has {', '.join(sorted(variants)) or 'none'}"
        )

    include: list[dict[str, Any]] = []
    if args.target in ("firmware", "firmware-and-uboot"):
        try:
            inputs = device_inputs.resolve_inputs(root, device, source)
        except ValueError as error:
            print(f"Error: {error}", file=sys.stderr)
            raise SystemExit(3)
        # Preserve existing device keys until they explicitly opt in. Firmware
        # feed changes must never affect the independent bootloader cache.
        cache_revision = (inputs["input_digest"][:16]
                          if device.build.get("firmware_lock") else source.revision[:12])
        include.append(
            {
                "device": device.id,
                "display_name": device.display_name,
                "source": source.id,
                "revision": source.revision,
                "kernel": source.kernel,
                "variant": variant.id,
                "package_set": variant.package_set,
                "target": "firmware",
                "driver": device.build.get("driver", "generic"),
                "status": device.status,
                "candidate": device.status != "verified",
                "cache_key": f"{device.id}-{source.id}-{variant.id}-{cache_revision}",
                "artifact": f"firmware-{device.id}-{source.id}-{variant.id}",
            }
        )
    if args.target in ("uboot", "firmware-and-uboot"):
        uboot = device.uboot or {}
        if uboot.get("mode") != "built":
            raise SystemExit(f"the device {device.id} does not build a boot loader")
        include.append(
            {
                "device": device.id,
                "display_name": device.display_name,
                "source": source.id,
                "revision": source.revision,
                "kernel": source.kernel,
                "variant": variant.id,
                "package_set": variant.package_set,
                "target": "uboot",
                "driver": "device-specific",
                "script": uboot.get("script", ""),
                "status": device.status,
                "candidate": device.status != "verified",
                "cache_key": f"{device.id}-{source.id}-uboot-{source.revision[:12]}",
                "artifact": f"uboot-{device.id}-{source.id}",
            }
        )
    return {"include": include}


def main(argv: Sequence[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    root = args.root.resolve()
    if args.list:
        print(json.dumps(selectable(root), indent=2))
        return 0
    print(json.dumps(build_matrix(args), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
