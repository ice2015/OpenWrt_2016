#!/usr/bin/env python3
"""Load, validate and list the V2 device descriptors.

``devices/<id>/device.yml`` is the V2 description of one device: its hardware,
its native target profile, the layers it contributes, its variants, its boot
loader contract, its partition table and how far it has been verified.

The descriptor carries the build wiring that used to live in
``manifests/devices/<id>.json``.  A device has exactly one descriptor: the
catalog refuses a directory and a JSON manifest that describe the same device.

The reader only uses the standard library.
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass, field
import json
from pathlib import Path
import re
import sys
from typing import Any, Sequence

try:  # pragma: no cover - import shim for script and package use
    from tools import yamlmin
except ImportError:  # pragma: no cover
    import yamlmin


UNRESOLVED = "UNRESOLVED"
STATUSES = ("verified", "candidate", "planned")
PACKAGE_SETS = ("base", "lite", "full", "custom")
ADDRESS_SPACES = ("nmbm-logical", "physical")
LAYER_FIELDS = ("config_layers", "feed_layers", "patch_layers", "overlay_layers")
ID_PATTERN = re.compile(r"^[a-z0-9][a-z0-9-]*$")


class DeviceError(ValueError):
    """Raised when a device descriptor cannot be parsed into the catalog."""


@dataclass(frozen=True)
class Variant:
    id: str
    display_name: str
    package_set: str
    status: str
    layers: dict[str, tuple[str, ...]] = field(default_factory=dict)
    notes: tuple[str, ...] = ()


@dataclass(frozen=True)
class Partition:
    label: str
    offset: int
    size: int

    def as_dict(self) -> dict[str, Any]:
        return {"label": self.label, "offset": self.offset, "size": self.size}


@dataclass(frozen=True)
class DeviceProfile:
    id: str
    display_name: str
    status: str
    target: str
    subtarget: str
    profile: str
    source: str
    soc: str = ""
    layers: dict[str, tuple[str, ...]] = field(default_factory=dict)
    variants: tuple[Variant, ...] = ()
    uboot: dict[str, Any] = field(default_factory=dict)
    partition_contract: dict[str, Any] = field(default_factory=dict)
    image: dict[str, Any] = field(default_factory=dict)
    build: dict[str, Any] = field(default_factory=dict)
    artifact_patterns: tuple[str, ...] = ()
    docs: tuple[str, ...] = ()
    notes: tuple[str, ...] = ()
    path: str = ""

    @property
    def build_ready(self) -> bool:
        """Whether a build may start for this device.

        This is a different question from the verification status: a device may
        be compiled as a candidate long before it was verified on hardware.
        """
        ready = self.build.get("ready")
        return True if ready is None else bool(ready)

    @property
    def build_blocked_reason(self) -> str:
        return str(self.build.get("blocked_reason", "") or "")

    def as_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "display_name": self.display_name,
            "status": self.status,
            "soc": self.soc,
            "target": self.target,
            "subtarget": self.subtarget,
            "profile": self.profile,
            "source": self.source,
            "layers": {key: list(value) for key, value in self.layers.items()},
            "variants": [
                {
                    "id": variant.id,
                    "display_name": variant.display_name,
                    "package_set": variant.package_set,
                    "status": variant.status,
                    "layers": {key: list(value) for key, value in variant.layers.items()},
                    "notes": list(variant.notes),
                }
                for variant in self.variants
            ],
            "uboot": self.uboot,
            "partition_contract": self.partition_contract,
            "image": self.image,
            "build": self.build,
            "artifact_patterns": list(self.artifact_patterns),
            "docs": list(self.docs),
            "notes": list(self.notes),
            "path": self.path,
        }


def _mapping(value: Any, path: Path, label: str) -> dict[str, Any]:
    if value is None:
        return {}
    if not isinstance(value, dict):
        raise DeviceError(f"{path}: {label} must be a mapping")
    return value


def _text(value: Any, path: Path, label: str) -> str:
    if value is None:
        return ""
    if not isinstance(value, str):
        raise DeviceError(f"{path}: {label} must be a string")
    return value.strip()


def _strings(value: Any, path: Path, label: str) -> tuple[str, ...]:
    if value is None:
        return ()
    if not isinstance(value, list) or not all(isinstance(item, str) for item in value):
        raise DeviceError(f"{path}: {label} must be an array of strings")
    return tuple(item.strip() for item in value if item.strip())


def _layers(value: Any, path: Path, label: str) -> dict[str, tuple[str, ...]]:
    mapping = _mapping(value, path, label)
    layers: dict[str, tuple[str, ...]] = {}
    for field_name in LAYER_FIELDS:
        layers[field_name] = _strings(mapping.get(field_name), path, f"{label}.{field_name}")
    return layers


def _variants(value: Any, path: Path) -> tuple[Variant, ...]:
    if value is None:
        return ()
    if not isinstance(value, list):
        raise DeviceError(f"{path}: variants must be an array")
    variants: list[Variant] = []
    for entry in value:
        mapping = _mapping(entry, path, "variants entries")
        identifier = _text(mapping.get("id"), path, "variants.id")
        if not identifier:
            raise DeviceError(f"{path}: every variant needs an id")
        variants.append(
            Variant(
                id=identifier,
                display_name=_text(mapping.get("display_name"), path, "variants.display_name")
                or identifier,
                package_set=_text(mapping.get("package_set"), path, "variants.package_set")
                or "custom",
                status=_text(mapping.get("status"), path, "variants.status") or "planned",
                layers=_layers(mapping.get("layers"), path, f"variants[{identifier}].layers"),
                notes=_strings(mapping.get("notes"), path, "variants.notes"),
            )
        )
    return tuple(variants)


def _partition_contract(value: Any, path: Path) -> dict[str, Any]:
    mapping = _mapping(value, path, "partition_contract")
    partitions: list[dict[str, Any]] = []
    for entry in mapping.get("partitions") or []:
        item = _mapping(entry, path, "partition_contract.partitions entries")
        partitions.append(
            {
                "label": _text(item.get("label"), path, "partition label"),
                "offset": item.get("offset"),
                "size": item.get("size"),
            }
        )
    contract = {
        "address_space": _text(mapping.get("address_space"), path, "partition_contract.address_space"),
        "unit": _text(mapping.get("unit"), path, "partition_contract.unit") or "bytes",
        "complete": bool(mapping.get("complete", True)),
        "partitions": partitions,
    }
    note = _text(mapping.get("note"), path, "partition_contract.note")
    if note:
        contract["note"] = note
    return contract


def _image_roles(value: Any, path: Path) -> list[dict[str, str]]:
    """Parse the image roles of a device.

    A role is either a plain name or a mapping that names the file suffix, the
    build rule and the purpose of the image.
    """
    if value is None:
        return []
    if not isinstance(value, list):
        raise DeviceError(f"{path}: image.roles must be an array")
    roles: list[dict[str, str]] = []
    for entry in value:
        if isinstance(entry, str):
            roles.append({"id": entry, "suffix": "", "rule": "", "purpose": ""})
            continue
        mapping = _mapping(entry, path, "image.roles entries")
        identifier = _text(mapping.get("id"), path, "image.roles.id")
        if not identifier:
            raise DeviceError(f"{path}: every image role needs an id")
        roles.append(
            {
                "id": identifier,
                "suffix": _text(mapping.get("suffix"), path, "image.roles.suffix"),
                "rule": _text(mapping.get("rule"), path, "image.roles.rule"),
                "purpose": _text(mapping.get("purpose"), path, "image.roles.purpose"),
            }
        )
    return roles


def load_device(path: Path, root: Path) -> DeviceProfile:
    """Load one device descriptor."""
    try:
        document = yamlmin.load(path)
    except yamlmin.YamlError as error:
        raise DeviceError(str(error)) from error
    document = _mapping(document, path, "the device descriptor")
    if document.get("schema_version") != 1:
        raise DeviceError(f"{path}: unsupported schema_version")
    identifier = _text(document.get("id"), path, "id")
    if not identifier:
        raise DeviceError(f"{path}: id is required")
    relative = path.relative_to(root).as_posix() if path.is_relative_to(root) else path.as_posix()

    image = _mapping(document.get("image"), path, "image")
    image["roles"] = _image_roles(image.get("roles"), path)

    return DeviceProfile(
        id=identifier,
        display_name=_text(document.get("display_name"), path, "display_name") or identifier,
        status=_text(document.get("status"), path, "status") or "planned",
        target=_text(document.get("target"), path, "target") or UNRESOLVED,
        subtarget=_text(document.get("subtarget"), path, "subtarget") or UNRESOLVED,
        profile=_text(document.get("profile"), path, "profile") or UNRESOLVED,
        source=_text(document.get("source"), path, "source"),
        soc=_text(document.get("soc"), path, "soc"),
        layers=_layers(document.get("layers"), path, "layers"),
        variants=_variants(document.get("variants"), path),
        uboot=_mapping(document.get("uboot"), path, "uboot"),
        partition_contract=_partition_contract(
            document.get("partition_contract"), path
        ),
        image=_mapping(document.get("image"), path, "image"),
        build=_mapping(document.get("build"), path, "build"),
        artifact_patterns=_strings(
            document.get("artifact_patterns"), path, "artifact_patterns"
        ),
        docs=_strings(document.get("docs"), path, "docs"),
        notes=_strings(document.get("notes"), path, "notes"),
        path=relative,
    )


def load_catalog(root: Path) -> tuple[DeviceProfile, ...]:
    """Load every device descriptor in ``devices/``."""
    root = root.resolve()
    devices: list[DeviceProfile] = []
    for path in sorted((root / "devices").glob("*/device.yml")):
        devices.append(load_device(path, root))
    return tuple(devices)


def _layer_errors(device: DeviceProfile, root: Path) -> list[str]:
    errors: list[str] = []
    layers: list[tuple[str, str]] = []
    for field_name, values in device.layers.items():
        layers.extend((field_name, value) for value in values)
    for variant in device.variants:
        for field_name, values in variant.layers.items():
            layers.extend((field_name, value) for value in values)
    for field_name, layer in layers:
        candidate = Path(layer)
        if candidate.is_absolute():
            errors.append(f"device {device.id}: {field_name} layer escapes repository: {layer}")
            continue
        resolved = (root / candidate).resolve()
        try:
            resolved.relative_to(root)
        except ValueError:
            errors.append(f"device {device.id}: {field_name} layer escapes repository: {layer}")
            continue
        parts = candidate.parts
        if len(parts) >= 2 and parts[0] == "devices" and parts[1] != device.id:
            errors.append(f"device {device.id}: {field_name} layer references another device: {layer}")
            continue
        if not resolved.exists():
            errors.append(f"device {device.id}: {field_name} layer is missing: {layer}")
    return errors


def validate_catalog(
    devices: Sequence[DeviceProfile],
    root: Path,
    source_ids: Sequence[str] = (),
) -> list[str]:
    """Return every problem of the device catalog."""
    root = root.resolve()
    errors: list[str] = []
    seen: set[str] = set()
    known_sources = set(source_ids)
    for device in devices:
        if device.id in seen:
            errors.append(f"duplicate device id: {device.id}")
        seen.add(device.id)
        if not ID_PATTERN.match(device.id):
            errors.append(f"device {device.id}: id must match {ID_PATTERN.pattern}")
        if device.status not in STATUSES:
            errors.append(
                f"device {device.id}: status must be one of {', '.join(STATUSES)}: {device.status}"
            )
        for field_name in ("target", "subtarget", "profile"):
            value = getattr(device, field_name)
            if not value:
                errors.append(f"device {device.id}: {field_name} is required")
            elif value == UNRESOLVED and device.status != "planned":
                errors.append(
                    f"device {device.id}: {field_name} may only stay UNRESOLVED while the device is planned"
                )
        if not device.source:
            errors.append(f"device {device.id}: source must name a source version")
        elif known_sources and device.source not in known_sources:
            errors.append(
                f"device {device.id}: source {device.source} is not registered in the source catalog"
            )
        if not device.variants:
            errors.append(f"device {device.id}: at least one variant is required")
        variant_ids: set[str] = set()
        for variant in device.variants:
            if variant.id in variant_ids:
                errors.append(f"device {device.id}: duplicate variant id: {variant.id}")
            variant_ids.add(variant.id)
            if variant.package_set not in PACKAGE_SETS:
                errors.append(
                    f"device {device.id}: variant {variant.id} package_set must be one of "
                    f"{', '.join(PACKAGE_SETS)}"
                )
            if variant.status not in STATUSES:
                errors.append(
                    f"device {device.id}: variant {variant.id} status must be one of "
                    f"{', '.join(STATUSES)}"
                )
        errors.extend(_layer_errors(device, root))

        uboot = device.uboot
        mode = _text(uboot.get("mode"), root / device.path, "uboot.mode")
        if mode not in ("built", "external"):
            errors.append(
                f"device {device.id}: uboot.mode must be built or external: {mode}"
            )
        if mode == "built":
            for key in ("lock", "script"):
                value = _text(uboot.get(key), root / device.path, f"uboot.{key}")
                if not value:
                    errors.append(f"device {device.id}: uboot.{key} is required")
                elif not (root / value).exists():
                    errors.append(f"device {device.id}: uboot.{key} is missing: {value}")

        contract = device.partition_contract
        partitions = contract.get("partitions") or []
        address_space = contract.get("address_space") or ""
        if address_space not in ADDRESS_SPACES:
            errors.append(
                f"device {device.id}: partition_contract.address_space must be one of "
                f"{', '.join(ADDRESS_SPACES)}"
            )
        if not partitions:
            errors.append(f"device {device.id}: the partition contract is empty")
        if not contract.get("complete", True) and device.status != "planned":
            errors.append(
                f"device {device.id}: an incomplete partition contract is only allowed while the device is planned"
            )
        previous_end = -1
        previous_label = ""
        for entry in partitions:
            label = entry.get("label") or ""
            offset = entry.get("offset")
            size = entry.get("size")
            if not label:
                errors.append(f"device {device.id}: a partition has no label")
            if not isinstance(offset, int) or offset < 0:
                errors.append(f"device {device.id}: partition {label} has no valid offset")
                continue
            if not isinstance(size, int) or size <= 0:
                errors.append(f"device {device.id}: partition {label} has no valid size")
                continue
            if offset < previous_end:
                errors.append(
                    f"device {device.id}: partition {label} overlaps {previous_label}"
                )
            previous_end = offset + size
            previous_label = label

        image = device.image
        image_size = image.get("image_size_kib")
        if image_size is not None and (not isinstance(image_size, int) or image_size <= 0):
            errors.append(f"device {device.id}: image.image_size_kib must be a positive integer")
        roles = image.get("roles") or []
        if not roles:
            errors.append(f"device {device.id}: image.roles must list the produced images")
        if not device.artifact_patterns:
            errors.append(f"device {device.id}: artifact_patterns must list the produced images")

        build = device.build
        driver = _text(build.get("driver"), root / device.path, "build.driver")
        if driver not in ("generic", "device-specific"):
            errors.append(
                f"device {device.id}: build.driver must be generic or device-specific: {driver}"
            )
        ready = build.get("ready")
        if ready is not None and not isinstance(ready, bool):
            errors.append(f"device {device.id}: build.ready must be true or false")
        if ready is False and not _text(build.get("blocked_reason"), root / device.path, "build.blocked_reason"):
            errors.append(
                f"device {device.id}: a device that is not ready needs a build.blocked_reason"
            )
        firmware_lock = build.get("firmware_lock")
        if firmware_lock is not None:
            if not isinstance(firmware_lock, str) or not firmware_lock.strip():
                errors.append(f"device {device.id}: build.firmware_lock must be a nonempty relative path")
            else:
                lock_path = (root / firmware_lock).resolve()
                if Path(firmware_lock).is_absolute() or not lock_path.is_relative_to(root.resolve()):
                    errors.append(f"device {device.id}: build.firmware_lock escapes the repository")
                elif not lock_path.is_file():
                    errors.append(f"device {device.id}: build.firmware_lock is missing: {firmware_lock}")
        script = _text(build.get("script"), root / device.path, "build.script")
        if script and not (root / script).exists():
            errors.append(f"device {device.id}: build.script is missing: {script}")

        for document in device.docs:
            if not (root / document).exists():
                errors.append(f"device {device.id}: a documented file is missing: {document}")
    return sorted(errors)


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    subparsers = parser.add_subparsers(dest="command", required=True)
    subparsers.add_parser("validate", help="validate every device descriptor")
    subparsers.add_parser("list", help="list the device descriptors")
    show = subparsers.add_parser("show", help="print one device descriptor as JSON")
    show.add_argument("id")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    try:
        devices = load_catalog(args.root)
    except DeviceError as error:
        print(error, file=sys.stderr)
        return 2
    source_ids: list[str] = []
    try:
        try:
            from tools import source_catalog
        except ImportError:  # pragma: no cover
            import source_catalog

        source_ids = [source.id for source in source_catalog.load_catalog(args.root)]
    except Exception:  # pragma: no cover - the source catalog is validated separately
        source_ids = []
    errors = validate_catalog(devices, args.root, source_ids)
    if errors:
        print("\n".join(errors), file=sys.stderr)
        return 2

    if args.command == "validate":
        print(f"Device catalog is valid ({len(devices)} devices).")
        return 0
    if args.command == "list":
        for device in devices:
            variants = ",".join(variant.id for variant in device.variants)
            print(
                "\t".join(
                    [
                        device.id,
                        device.status,
                        device.target,
                        device.subtarget,
                        device.profile,
                        variants,
                        device.path,
                    ]
                )
            )
        return 0

    for device in devices:
        if device.id == args.id:
            print(json.dumps(device.as_dict(), indent=2))
            return 0
    print(f"unknown device: {args.id}", file=sys.stderr)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
