#!/usr/bin/env python3
"""Load, validate and list the pinned source versions of the V2 catalog.

``sources/<id>.yml`` describes one source version: the upstream repository, the
branch it tracks, the commit the build checks out, the kernel series and the
feeds with their own pinned commits.  A source version either carries those
facts inline or names a device source lock that already holds them; the lock
wins so that a device and the catalog can never disagree about a revision.

The reader only uses the standard library so that repository validation never
has to install anything.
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
STATUSES = ("pinned", "candidate", "blocked")
SHA_PATTERN = re.compile(r"^[0-9a-f]{40}$")
ID_PATTERN = re.compile(r"^[a-z0-9][a-z0-9.-]*$")
KERNEL_PATTERN = re.compile(r"^\d+\.\d+(\.\d+)?$")


class SourceError(ValueError):
    """Raised when a source definition cannot be parsed into the catalog."""


@dataclass(frozen=True)
class Feed:
    id: str
    repository: str
    branch: str
    revision: str
    revision_date: str = ""

    def as_dict(self) -> dict[str, str]:
        return {
            "id": self.id,
            "repository": self.repository,
            "branch": self.branch,
            "revision": self.revision,
            "revision_date": self.revision_date,
        }


@dataclass(frozen=True)
class SourceVersion:
    id: str
    display_name: str
    status: str
    distribution: str
    repository: str
    branch: str
    revision: str
    kernel: str
    feeds: tuple[Feed, ...] = ()
    lock: str = ""
    feeds_lock: str = ""
    revision_date: str = ""
    notes: tuple[str, ...] = ()
    path: str = ""
    extra: dict[str, Any] = field(default_factory=dict)

    @property
    def pinned(self) -> bool:
        return self.status == "pinned"

    def as_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "display_name": self.display_name,
            "distribution": self.distribution,
            "status": self.status,
            "repository": self.repository,
            "branch": self.branch,
            "revision": self.revision,
            "revision_date": self.revision_date,
            "kernel": self.kernel,
            "lock": self.lock,
            "feeds_lock": self.feeds_lock,
            "feeds": [feed.as_dict() for feed in self.feeds],
            "notes": list(self.notes),
            "path": self.path,
        }


def _mapping(value: Any, path: Path, label: str) -> dict[str, Any]:
    if value is None:
        return {}
    if not isinstance(value, dict):
        raise SourceError(f"{path}: {label} must be a mapping")
    return value


def _text(value: Any, path: Path, label: str) -> str:
    if value is None:
        return ""
    if not isinstance(value, str):
        raise SourceError(f"{path}: {label} must be a string")
    return value.strip()


def _feeds(value: Any, path: Path) -> tuple[Feed, ...]:
    mapping = _mapping(value, path, "feeds")
    feeds: list[Feed] = []
    for name in sorted(mapping):
        entry = _mapping(mapping[name], path, f"feeds.{name}")
        feeds.append(
            Feed(
                id=name,
                repository=_text(entry.get("repository"), path, f"feeds.{name}.repository"),
                branch=_text(entry.get("branch"), path, f"feeds.{name}.branch"),
                revision=_text(entry.get("revision"), path, f"feeds.{name}.revision"),
                revision_date=_text(entry.get("revision_date"), path, f"feeds.{name}.revision_date"),
            )
        )
    return tuple(feeds)


def _from_feeds_lock(feeds_lock: Path, path: Path) -> tuple[Feed, ...]:
    """Read a ``name repository revision`` feed lock file."""
    try:
        text = feeds_lock.read_text(encoding="utf-8")
    except OSError as error:
        raise SourceError(f"{path}: cannot read the feed lock {feeds_lock}: {error}") from error
    feeds: list[Feed] = []
    for number, line in enumerate(text.splitlines(), start=1):
        entry = line.strip()
        if not entry or entry.startswith("#"):
            continue
        parts = entry.split()
        if len(parts) != 3:
            raise SourceError(
                f"{path}: {feeds_lock}:{number}: expected 'name repository revision'"
            )
        feeds.append(Feed(id=parts[0], repository=parts[1], branch="", revision=parts[2]))
    return tuple(feeds)


def _from_lock(lock_path: Path, path: Path) -> dict[str, Any]:
    """Read the source facts a device source lock already holds."""
    try:
        lock = json.loads(lock_path.read_text(encoding="utf-8"))
    except OSError as error:
        raise SourceError(f"{path}: cannot read the source lock {lock_path}: {error}") from error
    except json.JSONDecodeError as error:
        raise SourceError(f"{path}: invalid JSON in the source lock {lock_path}: {error.msg}") from error
    source = _mapping(lock.get("source"), path, "lock.source")
    feeds = []
    for entry in lock.get("feeds") or []:
        if not isinstance(entry, dict):
            raise SourceError(f"{path}: lock.feeds must be an array of objects")
        feeds.append(
            Feed(
                id=_text(entry.get("id"), path, "lock.feeds.id"),
                repository=_text(entry.get("repository"), path, "lock.feeds.repository"),
                branch=_text(entry.get("branch"), path, "lock.feeds.branch"),
                revision=_text(entry.get("revision"), path, "lock.feeds.revision"),
                revision_date=_text(entry.get("commit_date"), path, "lock.feeds.commit_date"),
            )
        )
    return {
        "repository": _text(source.get("repository"), path, "lock.source.repository"),
        "branch": _text(source.get("branch"), path, "lock.source.branch"),
        "revision": _text(source.get("revision"), path, "lock.source.revision"),
        "revision_date": _text(source.get("commit_date"), path, "lock.source.commit_date"),
        "kernel": _text(source.get("kernel"), path, "lock.source.kernel"),
        "feeds": tuple(feeds),
    }


def load_source(path: Path, root: Path) -> SourceVersion:
    """Load one source definition."""
    try:
        document = yamlmin.load(path)
    except yamlmin.YamlError as error:
        raise SourceError(str(error)) from error
    document = _mapping(document, path, "the source definition")
    relative = path.relative_to(root).as_posix() if path.is_relative_to(root) else path.as_posix()

    identifier = _text(document.get("id"), path, "id")
    if not identifier:
        raise SourceError(f"{path}: id is required")

    lock = _text(document.get("lock"), path, "lock")
    feeds_lock = _text(document.get("feeds_lock"), path, "feeds_lock")
    inline_feeds = _feeds(document.get("feeds"), path)
    repository = _text(document.get("repository"), path, "repository")
    branch = _text(document.get("branch"), path, "branch")
    revision = _text(document.get("revision"), path, "revision")
    revision_date = _text(document.get("revision_date"), path, "revision_date")
    kernel = _text(document.get("kernel"), path, "kernel")
    feeds = inline_feeds

    if lock:
        lock_path = (root / lock).resolve()
        try:
            lock_path.relative_to(root.resolve())
        except ValueError as error:
            raise SourceError(f"{path}: lock escapes the repository: {lock}") from error
        if not lock_path.is_file():
            raise SourceError(f"{path}: the source lock does not exist: {lock}")
        locked = _from_lock(lock_path, path)
        repository = locked["repository"]
        branch = locked["branch"]
        revision = locked["revision"]
        revision_date = locked["revision_date"]
        kernel = locked["kernel"]
        feeds = locked["feeds"] or feeds

    if feeds_lock:
        feeds_lock_path = (root / feeds_lock).resolve()
        try:
            feeds_lock_path.relative_to(root.resolve())
        except ValueError as error:
            raise SourceError(f"{path}: feeds_lock escapes the repository: {feeds_lock}") from error
        if not feeds_lock_path.is_file():
            raise SourceError(f"{path}: the feed lock does not exist: {feeds_lock}")
        feeds = _from_feeds_lock(feeds_lock_path, path)

    notes = document.get("notes") or []
    if not isinstance(notes, list) or not all(isinstance(item, str) for item in notes):
        raise SourceError(f"{path}: notes must be an array of strings")

    known = {
        "id",
        "display_name",
        "distribution",
        "status",
        "repository",
        "branch",
        "revision",
        "revision_date",
        "kernel",
        "feeds",
        "lock",
        "feeds_lock",
        "notes",
    }
    extra = {key: value for key, value in document.items() if key not in known}

    return SourceVersion(
        id=identifier,
        display_name=_text(document.get("display_name"), path, "display_name") or identifier,
        status=_text(document.get("status"), path, "status") or "blocked",
        distribution=_text(document.get("distribution"), path, "distribution") or identifier,
        repository=repository,
        branch=branch,
        revision=revision,
        revision_date=revision_date,
        kernel=kernel,
        feeds=feeds,
        lock=lock,
        feeds_lock=feeds_lock,
        notes=tuple(notes),
        path=relative,
        extra=extra,
    )


def load_catalog(root: Path) -> tuple[SourceVersion, ...]:
    """Load every source definition in ``sources/``."""
    root = root.resolve()
    directory = root / "sources"
    if not directory.is_dir():
        return ()
    sources: list[SourceVersion] = []
    for path in sorted(directory.glob("*.yml")):
        sources.append(load_source(path, root))
    return tuple(sources)


def _validate_feed(source: SourceVersion, feed: Feed) -> list[str]:
    errors: list[str] = []
    if not feed.repository.startswith("https://"):
        errors.append(f"source {source.id}: feed {feed.id} repository must use https")
    if not feed.branch and not source.feeds_lock:
        errors.append(f"source {source.id}: feed {feed.id} branch is required")
    if feed.revision != UNRESOLVED and not SHA_PATTERN.match(feed.revision):
        errors.append(
            f"source {source.id}: feed {feed.id} revision must be a 40 character commit id: {feed.revision}"
        )
    return errors


def validate_catalog(sources: Sequence[SourceVersion], root: Path) -> list[str]:
    """Return every problem of the source catalog."""
    root = root.resolve()
    errors: list[str] = []
    seen: set[str] = set()
    for source in sources:
        if source.id in seen:
            errors.append(f"duplicate source id: {source.id}")
        seen.add(source.id)
        if not ID_PATTERN.match(source.id):
            errors.append(f"source {source.id}: id must match {ID_PATTERN.pattern}")
        if source.status not in STATUSES:
            errors.append(
                f"source {source.id}: status must be one of {', '.join(STATUSES)}: {source.status}"
            )
        if not source.repository.startswith("https://"):
            errors.append(f"source {source.id}: repository must use https")
        if source.revision != UNRESOLVED and not SHA_PATTERN.match(source.revision):
            errors.append(
                f"source {source.id}: revision must be a 40 character commit id: {source.revision}"
            )
        if source.kernel != UNRESOLVED and not KERNEL_PATTERN.match(source.kernel):
            errors.append(f"source {source.id}: kernel must be a version like 6.6: {source.kernel}")
        if not source.feeds:
            errors.append(f"source {source.id}: at least one feed must be pinned")
        for feed in source.feeds:
            errors.extend(_validate_feed(source, feed))
        if source.status == "pinned":
            if source.revision == UNRESOLVED:
                errors.append(f"source {source.id}: a pinned source must have a revision")
            for feed in source.feeds:
                if feed.revision == UNRESOLVED:
                    errors.append(
                        f"source {source.id}: a pinned source must pin the {feed.id} feed"
                    )
        if source.status == "blocked":
            if source.revision != UNRESOLVED and all(
                feed.revision != UNRESOLVED for feed in source.feeds
            ):
                errors.append(
                    f"source {source.id}: a blocked source must keep at least one unresolved revision"
                )
        if source.lock:
            lock_path = (root / source.lock).resolve()
            if not lock_path.is_file():
                errors.append(f"source {source.id}: the source lock does not exist: {source.lock}")
    return sorted(errors)


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    subparsers = parser.add_subparsers(dest="command", required=True)
    subparsers.add_parser("validate", help="validate every source definition")
    subparsers.add_parser("list", help="list the source versions")
    show = subparsers.add_parser("show", help="print one source version as JSON")
    show.add_argument("id")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    try:
        sources = load_catalog(args.root)
    except SourceError as error:
        print(error, file=sys.stderr)
        return 2
    errors = validate_catalog(sources, args.root)
    if errors:
        print("\n".join(errors), file=sys.stderr)
        return 2

    if args.command == "validate":
        print(f"Source catalog is valid ({len(sources)} versions).")
        return 0
    if args.command == "list":
        for source in sources:
            print(
                "\t".join(
                    [
                        source.id,
                        source.status,
                        source.kernel or "UNRESOLVED",
                        source.revision,
                        source.path,
                    ]
                )
            )
        return 0

    for source in sources:
        if source.id == args.id:
            print(json.dumps(source.as_dict(), indent=2))
            return 0
    print(f"unknown source version: {args.id}", file=sys.stderr)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
