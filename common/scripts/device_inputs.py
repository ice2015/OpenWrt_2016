#!/usr/bin/env python3
"""Resolve explicitly opted-in device feed pins without mutating source catalogs."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import re
from typing import Any

SHA = re.compile(r"[0-9a-f]{40}\Z")


def resolve_inputs(root: Path, device: Any, source: Any) -> dict:
    """Return source facts, effective feeds and a deterministic cache identity.

    A device lock may upgrade existing feed commits, not replace repositories,
    introduce feeds, or silently change the firmware source. Callers convert
    ValueError to the repository's build-not-ready exit status before fetching.
    """
    result = {
        'repository': source.repository,
        'revision': source.revision,
        'kernel': source.kernel,
        'feeds': [feed.as_dict() for feed in source.feeds],
    }
    lock_name = device.build.get('firmware_lock')
    if lock_name:
        if not isinstance(lock_name, str):
            raise ValueError('firmware_lock must be a repository-relative path')
        root = root.resolve()
        path = (root / lock_name).resolve()
        if Path(lock_name).is_absolute() or not path.is_relative_to(root):
            raise ValueError('firmware_lock escapes the repository')
        try:
            lock = json.loads(path.read_text(encoding='utf-8'))
        except (OSError, ValueError) as error:
            raise ValueError(f'cannot read firmware_lock: {error}') from error
        if not isinstance(lock, dict) or not isinstance(lock.get('source'), dict):
            raise ValueError('firmware_lock must contain a source mapping')
        for key in ('repository', 'revision', 'kernel'):
            if lock['source'].get(key) != result[key]:
                raise ValueError(f'firmware_lock source {key} does not match catalog')
        feeds = lock.get('feeds')
        if not isinstance(feeds, list) or not feeds:
            raise ValueError('firmware_lock feeds must be a nonempty array')
        expected = {feed['id']: feed['repository'] for feed in result['feeds']}
        seen = set()
        for feed in feeds:
            if not isinstance(feed, dict):
                raise ValueError('each firmware_lock feed must be a mapping')
            name = feed.get('id')
            if not isinstance(name, str) or name in seen or name not in expected:
                raise ValueError('unknown or duplicate firmware_lock feed')
            seen.add(name)
            repo = feed.get('repository')
            if not isinstance(repo, str) or not repo.startswith('https://') or repo != expected[name]:
                raise ValueError(f'feed {name} repository differs from catalog')
            revision = feed.get('revision')
            if not isinstance(revision, str) or not SHA.fullmatch(revision):
                raise ValueError(f'feed {name} needs a full resolved commit SHA')
        if seen != set(expected):
            raise ValueError('firmware_lock must preserve the complete feed list')
        result['feeds'] = [dict(feed) for feed in feeds]
    # Dates and annotation changes are not build input changes. Feed order does
    # matter to provider precedence, so preserve it rather than sorting feeds.
    identity = {key: result[key] for key in ('repository', 'revision', 'kernel')}
    identity['feeds'] = [{key: feed[key] for key in ('id', 'repository', 'revision')}
                         for feed in result['feeds']]
    result['input_digest'] = hashlib.sha256(
        json.dumps(identity, sort_keys=True, separators=(',', ':')).encode()
    ).hexdigest()
    return result
