#!/usr/bin/env python3
"""NX30 Pro 24.10 gates; configuration checks are not compile/boot evidence."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import re
import sys

SYMBOL = re.compile(r'CONFIG_[A-Za-z0-9_-]+\Z')
SETTING = re.compile(r'(CONFIG_[A-Za-z0-9_-]+)=(.*)\Z')
UNSET = re.compile(r'# (CONFIG_[A-Za-z0-9_-]+) is not set\Z')


def audit_config(config: str, lock: dict, variant: str) -> list[str]:
    """Require built-in packages and forbid excluded built-in/modular packages.

    The caller must pass the actual final .config after feeds and defconfig.
    Synthetic unit-test configurations only test this gate, not availability.
    """
    if variant not in ('base', 'full'):
        raise ValueError('variant must be base or full')
    contracts = lock.get('package_contract')
    if not isinstance(contracts, dict) or not isinstance(contracts.get(variant), dict):
        raise ValueError('missing package_contract for variant')
    contract = contracts[variant]
    for key in ('required', 'excluded'):
        values = contract.get(key)
        if not isinstance(values, list) or not values or any(
            not isinstance(value, str) or not SYMBOL.fullmatch(value) for value in values
        ):
            raise ValueError(f'package_contract {key} must be a nonempty list of CONFIG symbols')
        if len(values) != len(set(values)):
            raise ValueError(f'package_contract {key} contains duplicate symbols')
    if set(contract['required']) & set(contract['excluded']):
        raise ValueError('package_contract requires and excludes the same symbol')
    errors = []
    states = {}
    for number, line in enumerate(config.splitlines(), 1):
        match = SETTING.fullmatch(line.strip())
        unset = UNSET.fullmatch(line.strip())
        if not match and not unset:
            continue
        key = (match or unset).group(1)
        state = match.group(2) if match else 'n'
        if key in states:
            errors.append(f'duplicate final config symbol {key} at line {number}')
        states[key] = state
    for key in contract['required']:
        if states.get(key) != 'y':
            errors.append(f'{key} must be built-in (=y), got {states.get(key, "absent")}')
    for key in contract['excluded']:
        if states.get(key) in ('y', 'm'):
            errors.append(f'{key} must be excluded, got {states[key]}')
    return errors


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='command', required=True)
    config = commands.add_parser('config')
    config.add_argument('--config', type=Path, required=True)
    config.add_argument('--lock', type=Path, required=True)
    config.add_argument('--variant', choices=('base', 'full'), required=True)
    args = parser.parse_args(argv)
    try:
        lock = json.loads(args.lock.read_text(encoding='utf-8'))
        if not isinstance(lock, dict):
            raise ValueError('lock must be a JSON object')
        errors = audit_config(args.config.read_text(encoding='utf-8'), lock, args.variant)
    except (OSError, ValueError) as error:
        print(f'Error: {error}', file=sys.stderr)
        return 3
    print(json.dumps({'variant': args.variant, 'errors': errors,
                      'scope': 'config-only-not-build-or-device-proof'}, indent=2))
    return 1 if errors else 0


if __name__ == '__main__':
    raise SystemExit(main())
