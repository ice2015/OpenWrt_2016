#!/usr/bin/env python3
"""A restricted YAML subset reader that only needs the standard library.

The repository validates manifests and build definitions on machines that must
not install anything, so a full YAML implementation is not available.  This
module reads the small, explicit subset that this repository writes itself:

* block mappings and block sequences indented with spaces;
* plain, single quoted and double quoted scalars;
* the literal scalars ``true``, ``false``, ``null`` and integers;
* flow sequences of scalars (``[a, b]``);
* ``#`` comments on their own line or after a value.

Everything else is refused with the file name and the line number: anchors,
aliases, tags, multiple documents, block scalars, flow mappings and tab
indentation are rejected instead of being interpreted in a surprising way.
The reader never executes or evaluates its input.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any


class YamlError(ValueError):
    """Raised when a document uses a construct outside the supported subset."""


@dataclass(frozen=True)
class _Line:
    number: int
    indent: int
    text: str


_BOOL_TRUE = {"true", "yes", "on"}
_BOOL_FALSE = {"false", "no", "off"}
_NULL = {"", "null", "~"}
_ESCAPES = {"n": "\n", "t": "\t", "r": "\r", "\\": "\\", '"': '"', "/": "/", "0": "\0"}


def _strip_comment(text: str, number: int, name: str) -> str:
    """Remove a trailing ``#`` comment that is not inside a quoted scalar."""
    quote: str | None = None
    index = 0
    while index < len(text):
        char = text[index]
        if quote:
            if quote == '"' and char == "\\":
                index += 2
                continue
            if char == quote:
                quote = None
            index += 1
            continue
        if char in "'\"":
            quote = char
            index += 1
            continue
        if char == "#" and (index == 0 or text[index - 1] in " \t"):
            return text[:index].rstrip()
        index += 1
    if quote:
        raise YamlError(f"{name}:{number}: unterminated quoted scalar")
    return text.rstrip()


def _read_lines(text: str, name: str) -> list[_Line]:
    lines: list[_Line] = []
    for number, raw in enumerate(text.splitlines(), start=1):
        stripped = raw.lstrip(" ")
        if stripped.startswith("\t"):
            raise YamlError(f"{name}:{number}: tab indentation is not allowed")
        content = _strip_comment(raw, number, name)
        if not content.strip():
            continue
        indent = len(content) - len(content.lstrip(" "))
        lines.append(_Line(number=number, indent=indent, text=content.strip()))
    return lines


def _unescape(value: str, number: int, name: str) -> str:
    result: list[str] = []
    index = 0
    while index < len(value):
        char = value[index]
        if char == "\\":
            index += 1
            if index >= len(value):
                raise YamlError(f"{name}:{number}: dangling escape in double quoted scalar")
            escaped = value[index]
            if escaped not in _ESCAPES:
                raise YamlError(f"{name}:{number}: unsupported escape \\{escaped}")
            result.append(_ESCAPES[escaped])
            index += 1
            continue
        result.append(char)
        index += 1
    return "".join(result)


def _parse_flow_sequence(token: str, number: int, name: str) -> list[Any]:
    if not token.endswith("]"):
        raise YamlError(f"{name}:{number}: unterminated flow sequence")
    body = token[1:-1].strip()
    if not body:
        return []
    items: list[str] = []
    current: list[str] = []
    quote: str | None = None
    for char in body:
        if quote:
            current.append(char)
            if char == quote:
                quote = None
            continue
        if char in "'\"":
            quote = char
            current.append(char)
            continue
        if char == ",":
            items.append("".join(current).strip())
            current = []
            continue
        if char in "[{":
            raise YamlError(f"{name}:{number}: nested flow collections are not supported")
        current.append(char)
    if quote:
        raise YamlError(f"{name}:{number}: unterminated quoted scalar in flow sequence")
    tail = "".join(current).strip()
    if tail:
        items.append(tail)
    return [_parse_scalar(item, number, name) for item in items]


def _parse_scalar(token: str, number: int, name: str) -> Any:
    token = token.strip()
    if not token:
        return None
    if token.startswith("!"):
        raise YamlError(f"{name}:{number}: tags are not supported")
    if token.startswith("&") or token.startswith("*"):
        raise YamlError(f"{name}:{number}: anchors and aliases are not supported")
    if token.startswith("|") or token.startswith(">"):
        raise YamlError(f"{name}:{number}: block scalars are not supported")
    if token.startswith("{"):
        raise YamlError(f"{name}:{number}: flow mappings are not supported")
    if token.startswith("["):
        return _parse_flow_sequence(token, number, name)
    if token.startswith('"'):
        if len(token) < 2 or not token.endswith('"'):
            raise YamlError(f"{name}:{number}: unterminated double quoted scalar")
        return _unescape(token[1:-1], number, name)
    if token.startswith("'"):
        if len(token) < 2 or not token.endswith("'"):
            raise YamlError(f"{name}:{number}: unterminated single quoted scalar")
        return token[1:-1].replace("''", "'")
    lowered = token.lower()
    if lowered in _BOOL_TRUE:
        return True
    if lowered in _BOOL_FALSE:
        return False
    if lowered in _NULL:
        return None
    try:
        return int(token)
    except ValueError:
        pass
    return token


def _split_key(text: str, number: int, name: str) -> tuple[str, str]:
    """Split ``key: value`` outside of quotes."""
    quote: str | None = None
    index = 0
    while index < len(text):
        char = text[index]
        if quote:
            if quote == '"' and char == "\\":
                index += 2
                continue
            if char == quote:
                quote = None
            index += 1
            continue
        if char in "'\"":
            quote = char
            index += 1
            continue
        if char == ":" and (index + 1 == len(text) or text[index + 1] in " \t"):
            return text[:index].strip(), text[index + 1 :].strip()
        index += 1
    raise YamlError(f"{name}:{number}: expected 'key: value' but found {text!r}")


class _Reader:
    def __init__(self, lines: list[_Line], name: str) -> None:
        self._lines = lines
        self._name = name
        self._index = 0

    def _peek(self) -> _Line | None:
        if self._index >= len(self._lines):
            return None
        return self._lines[self._index]

    def _next(self) -> _Line:
        line = self._lines[self._index]
        self._index += 1
        return line

    def parse(self) -> Any:
        if not self._lines:
            return {}
        value = self._parse_block(self._lines[0].indent)
        remaining = self._peek()
        if remaining is not None:
            raise YamlError(f"{self._name}:{remaining.number}: unexpected content")
        return value

    def _parse_block(self, indent: int) -> Any:
        line = self._peek()
        if line is None:
            return None
        if line.text == "-" or line.text.startswith("- "):
            return self._parse_sequence(indent)
        return self._parse_mapping(indent)

    def _parse_sequence(self, indent: int) -> list[Any]:
        items: list[Any] = []
        while True:
            line = self._peek()
            if line is None or line.indent != indent:
                break
            if not (line.text == "-" or line.text.startswith("- ")):
                break
            self._next()
            remainder = line.text[1:].strip()
            if not remainder:
                nested = self._peek()
                if nested is not None and nested.indent > indent:
                    items.append(self._parse_block(nested.indent))
                else:
                    items.append(None)
                continue
            try:
                key, value = _split_key(remainder, line.number, self._name)
            except YamlError:
                items.append(_parse_scalar(remainder, line.number, self._name))
                continue
            entry: dict[str, Any] = {}
            self._assign(entry, key, value, line.number, indent)
            nested = self._peek()
            if nested is not None and nested.indent > indent:
                extra = self._parse_mapping(nested.indent)
                for extra_key, extra_value in extra.items():
                    if extra_key in entry:
                        raise YamlError(
                            f"{self._name}:{nested.number}: duplicate key {extra_key!r}"
                        )
                    entry[extra_key] = extra_value
            items.append(entry)
        return items

    def _parse_mapping(self, indent: int) -> dict[str, Any]:
        mapping: dict[str, Any] = {}
        while True:
            line = self._peek()
            if line is None or line.indent != indent:
                break
            if line.text == "-" or line.text.startswith("- "):
                break
            self._next()
            key, value = _split_key(line.text, line.number, self._name)
            self._assign(mapping, key, value, line.number, indent)
        return mapping

    def _assign(
        self, mapping: dict[str, Any], key: str, value: str, number: int, indent: int
    ) -> None:
        name = _parse_scalar(key, number, self._name)
        if not isinstance(name, str) or not name:
            raise YamlError(f"{self._name}:{number}: keys must be non-empty strings")
        if name in mapping:
            raise YamlError(f"{self._name}:{number}: duplicate key {name!r}")
        if value != "":
            mapping[name] = _parse_scalar(value, number, self._name)
            return
        nested = self._peek()
        if nested is None:
            mapping[name] = None
            return
        if nested.indent == indent and (nested.text == "-" or nested.text.startswith("- ")):
            mapping[name] = self._parse_sequence(indent)
            return
        if nested.indent > indent:
            mapping[name] = self._parse_block(nested.indent)
            return
        mapping[name] = None


def loads(text: str, name: str = "<string>") -> Any:
    """Parse ``text`` and return plain Python data."""
    if text.startswith("---") or text.startswith("%"):
        raise YamlError(f"{name}: multi document streams are not supported")
    return _Reader(_read_lines(text, name), name).parse()


def load(path: Path) -> Any:
    """Parse the file at ``path``."""
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as error:
        raise YamlError(f"cannot read {path}: {error}") from error
    return loads(text, str(path))
