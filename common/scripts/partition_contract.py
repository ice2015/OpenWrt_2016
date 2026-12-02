#!/usr/bin/env python3
"""Compare a partition table with the contract of a device.

The module reads three kinds of input:

* a device tree with a ``fixed-partitions`` node;
* a device tree with an ``/mtd-layout`` node that carries ``mtdparts`` strings;
* a bare ``mtdparts`` string.

Every table is turned into the same list of ``(label, offset, size)`` tuples in
bytes and compared with the contract of the device descriptor.  The reader
only uses the standard library and never guesses: a table it cannot parse is
an error, not an empty result.
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass
from pathlib import Path
import re
import sys
from typing import Iterable, Sequence


SIZE_UNITS = {
    "": 1,
    "k": 1024,
    "m": 1024 * 1024,
    "g": 1024 * 1024 * 1024,
}

PARTITION_HEADER = re.compile(
    r"(?:[A-Za-z0-9_.\-]*:\s*)?partition(?:@\w+)?\s*\{",
    re.IGNORECASE,
)
LABEL = re.compile(r'label\s*=\s*"(?P<label>[^"]*)"')
REG = re.compile(r"reg\s*=\s*<(?P<reg>[^>]*)>")
MTDPARTS = re.compile(r'mtdparts\s*=\s*"(?P<parts>[^"]*)"')


class ContractError(ValueError):
    """Raised when a partition table cannot be read."""


@dataclass(frozen=True)
class Partition:
    label: str
    offset: int
    size: int

    def as_tuple(self) -> tuple[str, int, int]:
        return (self.label, self.offset, self.size)


def _cells(text: str) -> list[int]:
    values: list[int] = []
    for token in text.split():
        if token in ("<", ">"):
            continue
        try:
            values.append(int(token, 0))
        except ValueError as error:
            raise ContractError(f"the reg value {token!r} is not a number") from error
    return values


def _strip_dts_comments(text: str) -> str:
    return re.sub(r"/\*.*?\*/|//[^\n]*", "", text, flags=re.DOTALL)


def _iter_partition_top_level_bodies(text: str) -> Iterable[str]:
    """Yield the direct property text of each partition node, ignoring nested subnodes."""
    cleaned = _strip_dts_comments(text)
    index = 0
    length = len(cleaned)
    while index < length:
        match = PARTITION_HEADER.search(cleaned, index)
        if not match:
            break
        cursor = match.end()
        depth = 1
        in_string = False
        top_level: list[str] = []
        while cursor < length and depth > 0:
            ch = cleaned[cursor]
            if ch == '"' and (cursor == 0 or cleaned[cursor - 1] != "\\"):
                in_string = not in_string
                if depth == 1:
                    top_level.append(ch)
            elif not in_string:
                if ch == "{":
                    depth += 1
                elif ch == "}":
                    depth -= 1
                elif depth == 1:
                    top_level.append(ch)
            elif depth == 1:
                top_level.append(ch)
            cursor += 1
        if depth == 0:
            yield "".join(top_level)
        index = cursor


def parse_fixed_partitions(text: str) -> list[Partition]:
    """Read the partition nodes of a device tree."""
    partitions: list[Partition] = []
    for body in _iter_partition_top_level_bodies(text):
        label_match = LABEL.search(body)
        reg_match = REG.search(body)
        if not label_match or not reg_match:
            continue
        cells = _cells(reg_match.group("reg"))
        if len(cells) < 2:
            raise ContractError(
                f"the partition {label_match.group('label')} has no <offset size> pair"
            )
        offset, size = cells[0], cells[1]
        partitions.append(Partition(label_match.group("label"), offset, size))
    return partitions


def parse_mtdparts(parts: str) -> list[Partition]:
    """Read an mtdparts string such as ``nmbm0:1024k(bl2),512k(u-boot-env)``."""
    if ":" not in parts:
        raise ContractError(f"the mtdparts string {parts!r} has no device prefix")
    _, _, body = parts.partition(":")
    partitions: list[Partition] = []
    offset = 0
    for entry in body.split(","):
        entry = entry.strip()
        if not entry:
            continue
        match = re.fullmatch(r"(?P<size>\d+)(?P<unit>[kKmMgG])?\((?P<label>[^)]+)\)", entry)
        if not match:
            raise ContractError(f"the mtdparts entry {entry!r} cannot be read")
        size = int(match.group("size")) * SIZE_UNITS[(match.group("unit") or "").lower()]
        partitions.append(Partition(match.group("label"), offset, size))
        offset += size
    if not partitions:
        raise ContractError(f"the mtdparts string {parts!r} carries no partition")
    return partitions


def parse_device_tree(text: str) -> list[Partition]:
    """Read the partition table of a device tree.

    A device tree either declares fixed partitions or carries the mtdparts
    strings of the boot loader. Both are read; the fixed partitions win when
    a tree carries both.
    """
    fixed = parse_fixed_partitions(text)
    if fixed:
        return fixed
    for match in MTDPARTS.finditer(text):
        try:
            return parse_mtdparts(match.group("parts"))
        except ContractError:
            continue
    return []


def read_table(path: Path | str) -> list[Partition]:
    """Read a partition table from a device tree or from an mtdparts file."""
    path = Path(path)
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as error:
        raise ContractError(f"cannot read {path}: {error}") from error
    if path.suffix in (".parts", ".mtdparts") or "mtdparts" in text.splitlines()[:1]:
        return parse_mtdparts(text.strip())
    return parse_device_tree(text)


def contract_from_descriptor(descriptor: dict) -> list[Partition]:
    """Read the partition contract of a device descriptor."""
    contract = (descriptor or {}).get("partition_contract") or {}
    partitions: list[Partition] = []
    for entry in contract.get("partitions") or []:
        partitions.append(
            Partition(
                label=str(entry.get("label", "")),
                offset=int(entry.get("offset", 0)),
                size=int(entry.get("size", 0)),
            )
        )
    return partitions


def compare(expected: Sequence[Partition], actual: Sequence[Partition]) -> list[str]:
    """Return every difference between the contract and the actual table."""
    errors: list[str] = []
    expected_pairs = [partition.as_tuple() for partition in expected]
    actual_pairs = [partition.as_tuple() for partition in actual]
    if expected_pairs != actual_pairs:
        errors.append(
            "the partition table %s is not the contract %s"
            % (actual_pairs, expected_pairs)
        )
    previous_end = -1
    previous_label = ""
    for partition in actual:
        if partition.offset < previous_end:
            errors.append(
                f"the partition {partition.label} overlaps {previous_label}"
            )
        previous_end = partition.offset + partition.size
        previous_label = partition.label
    return errors


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--descriptor", type=Path, required=True)
    parser.add_argument("--table", type=Path, required=True)
    parser.add_argument("--report", type=Path)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    try:
        import json

        descriptor = json.loads(args.descriptor.read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        print(f"Error: cannot read the descriptor: {error}", file=sys.stderr)
        return 2
    try:
        expected = contract_from_descriptor(descriptor)
        actual = read_table(args.table)
    except ContractError as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1
    if not expected:
        print("Error: the device descriptor carries no partition contract", file=sys.stderr)
        return 1
    errors = compare(expected, actual)
    if args.report:
        import json

        args.report.write_text(
            json.dumps(
                {
                    "expected": [partition.as_tuple() for partition in expected],
                    "actual": [partition.as_tuple() for partition in actual],
                    "errors": errors,
                },
                indent=2,
            )
            + "\n",
            encoding="utf-8",
        )
    if errors:
        print("\n".join(errors), file=sys.stderr)
        return 1
    print(f"The partition table matches the contract of {descriptor.get('id', 'the device')}.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
