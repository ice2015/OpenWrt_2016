#!/usr/bin/env python3
"""Merge OpenWrt configuration fragments in layer order.

The merge keeps the native ``CONFIG_...`` syntax and nothing else.  A later
layer overrides an earlier one symbol by symbol, which is what the layering
rule of this repository asks for:

    common -> distribution -> device -> variant

Only the settings survive the merge; the comments of the fragments are not
copied into the result, because the merged file is an input of ``make
defconfig`` and not a document.
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass
from pathlib import Path
import re
import sys
from typing import Sequence


# OpenWrt package symbols carry hyphens: CONFIG_PACKAGE_luci-ssl-openssl is a
# normal symbol. A reader that only accepts letters, digits and underscores
# silently drops exactly those requests.
SYMBOL = re.compile(r"^(?P<symbol>CONFIG_[A-Za-z0-9_-]+)=(?P<value>.*)$")
DISABLED = re.compile(r"^# (?P<symbol>CONFIG_[A-Za-z0-9_-]+) is not set$")


class MergeError(ValueError):
    """Raised when a fragment cannot be read."""


@dataclass(frozen=True)
class Setting:
    symbol: str
    value: str

    def render(self) -> str:
        if self.value == "n":
            return f"# {self.symbol} is not set"
        return f"{self.symbol}={self.value}"


def parse_fragment(text: str, name: str) -> list[Setting]:
    """Read the settings of one fragment."""
    settings: list[Setting] = []
    for number, line in enumerate(text.splitlines(), start=1):
        entry = line.strip()
        if not entry or entry.startswith("#"):
            disabled = DISABLED.match(entry)
            if disabled:
                settings.append(Setting(disabled.group("symbol"), "n"))
            continue
        matched = SYMBOL.match(entry)
        if not matched:
            raise MergeError(f"{name}:{number}: not a native config line: {entry}")
        settings.append(Setting(matched.group("symbol"), matched.group("value")))
    return settings


def merge(paths: Sequence[Path]) -> list[Setting]:
    """Merge fragments in order; a later layer wins."""
    merged: dict[str, Setting] = {}
    order: list[str] = []
    for path in paths:
        try:
            text = path.read_text(encoding="utf-8")
        except OSError as error:
            raise MergeError(f"cannot read the fragment {path}: {error}") from error
        for setting in parse_fragment(text, str(path)):
            if setting.symbol not in merged:
                order.append(setting.symbol)
            merged[setting.symbol] = setting
    return [merged[symbol] for symbol in order]


def render(settings: Sequence[Setting]) -> str:
    return "".join(f"{setting.render()}\n" for setting in settings)


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("fragments", nargs="+", type=Path)
    parser.add_argument("--output", type=Path)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    try:
        settings = merge(args.fragments)
    except MergeError as error:
        print(f"Error: {error}", file=sys.stderr)
        return 2
    text = render(settings)
    if args.output:
        args.output.write_text(text, encoding="utf-8")
    else:
        sys.stdout.write(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
