"""Read UTF-8 YAML for the runtime and repository commands, rejecting duplicate and merge keys."""

from __future__ import annotations

from pathlib import Path
import os
from typing import Any

import yaml

from .source_markdown.positions import SourceCoordinates
from .json_values import check_json_structure
from .repository_files import bounded_file_read, InputError, DEFAULT_CAPTURE_LIMITS


MAX_YAML_NODES = 1_000_000


class YamlLoadError(RuntimeError):
    """Raised when YAML cannot be decoded or parsed."""


class UniqueKeySafeLoader(yaml.SafeLoader):
    """Safe YAML loader that rejects duplicate mapping keys and YAML merges."""

    def __init__(self, stream):
        self._composed_nodes = 0
        super().__init__(stream)

    def compose_node(self, parent, index):
        self._composed_nodes += 1
        if self._composed_nodes > MAX_YAML_NODES:
            raise yaml.composer.ComposerError(None, None, "YAML input exceeds the supported node limit.",
                                             self.peek_event().start_mark)
        return super().compose_node(parent, index)


def _construct_unique_mapping(
    loader: UniqueKeySafeLoader,
    node: yaml.MappingNode,
    deep: bool = False,
) -> dict[Any, Any]:
    mapping: dict[Any, Any] = {}
    for key_node, value_node in node.value:
        if key_node.tag == "tag:yaml.org,2002:merge":
            raise yaml.constructor.ConstructorError(
                "while constructing a mapping",
                node.start_mark,
                "YAML merge keys (<<) are not supported; write each field explicitly.",
                key_node.start_mark,
            )
        key = loader.construct_object(key_node, deep=deep)
        try:
            duplicate = key in mapping
        except TypeError as exc:
            raise yaml.constructor.ConstructorError(
                "while constructing a mapping",
                node.start_mark,
                "found unhashable key",
                key_node.start_mark,
            ) from exc
        if duplicate:
            raise yaml.constructor.ConstructorError(
                "while constructing a mapping",
                node.start_mark,
                f"found duplicate key {key!r}",
                key_node.start_mark,
            )
        mapping[key] = loader.construct_object(value_node, deep=deep)
    return mapping


UniqueKeySafeLoader.add_constructor(
    yaml.resolver.BaseResolver.DEFAULT_MAPPING_TAG,
    _construct_unique_mapping,
)


class UntrustedLoader(UniqueKeySafeLoader):
    """Reject aliases during composition, before constructing shared containers."""

    def compose_node(self, parent, index):
        event = self.peek_event()
        if isinstance(event, yaml.AliasEvent):
            message = "YAML aliases are not supported; write each value explicitly."
            if getattr(index, "tag", None) == "tag:yaml.org,2002:merge":
                message = "YAML merge keys (<<) are not supported; write each field explicitly."
            raise yaml.composer.ComposerError(None, None, message, event.start_mark)
        return super().compose_node(parent, index)


def _load(content: bytes, loader) -> Any:
    if len(content) > DEFAULT_CAPTURE_LIMITS.file_bytes:
        raise YamlLoadError("YAML input exceeds the supported byte limit.")
    try:
        return yaml.load(content.decode("utf-8"), Loader=loader)
    except RecursionError as exc:
        raise YamlLoadError("YAML nesting exceeds the loader's capacity.") from exc
    except (UnicodeDecodeError, yaml.YAMLError) as exc:
        raise YamlLoadError(str(exc)) from exc


def load_yaml_bytes(content: bytes) -> Any:
    """Load untrusted UTF-8 YAML without aliases, duplicate keys, or merges."""
    return _load(content, UntrustedLoader)


def load_trusted_yaml_bytes(content: bytes) -> Any:
    """Load an explicitly alias-bearing resource with bounded expansion.

    Installed schemas/layouts and selected modeler guidance bundles use this
    path. The guidance exception applies to external packages too; it does not
    establish package trust. Manifests and lifecycle records must instead use
    load_yaml_bytes. Duplicate and merge keys remain invalid in every resource.
    """
    value = _load(content, UniqueKeySafeLoader)
    try:
        check_json_structure(value)
    except (ValueError, RecursionError) as exc:
        raise YamlLoadError(str(exc)) from exc
    return value


def load_yaml(path: Path) -> Any:
    """Load one YAML document from a repository path."""

    return load_yaml_bytes(_read_yaml(path))


def load_trusted_yaml(path: Path) -> Any:
    """Load an alias-bearing resource under load_trusted_yaml_bytes rules."""
    return load_trusted_yaml_bytes(_read_yaml(path))


def _read_yaml(path):
    try:
        # POSIX must not block opening a FIFO before fstat rejects it.
        # On Windows use binary mode so a DOS EOF byte cannot truncate input.
        flags = os.O_BINARY if os.name == "nt" else os.O_NONBLOCK
        descriptor = os.open(path, os.O_RDONLY | flags)
        try:
            with os.fdopen(descriptor, "rb", closefd=False) as stream:
                return bounded_file_read(stream)
        finally:
            os.close(descriptor)
    except InputError as exc:
        raise YamlLoadError(str(exc)) from exc


class MetadataLoader(UniqueKeySafeLoader):
    def compose_node(self, parent, index):
        event = self.peek_event()
        if (
            isinstance(event, yaml.AliasEvent)
            or getattr(event, "tag", None) is not None
        ):
            raise yaml.composer.ComposerError(
                None,
                None,
                "Context metadata prohibits aliases and explicit tags.",
                event.start_mark,
            )
        return super().compose_node(parent, index)


def decode_context_yaml(text: str) -> tuple[object, dict]:
    """Return the value and YAML marks using the source LF/CRLF/CR coordinates."""
    coordinates = SourceCoordinates(text)
    loader = MetadataLoader(text)
    try:
        node = loader.get_single_node()
        if node is None:
            return None, {}
        value = loader.construct_document(node)
        marks = {}
        pending = [("", node)]
        while pending:
            pointer, item = pending.pop()
            marks[pointer] = tuple(
                _source_mark(mark, coordinates) for mark in (item.start_mark, item.end_mark)
            )
            if isinstance(item, yaml.MappingNode):
                for key, child in item.value:
                    key_pointer = key.value.replace("~", "~0").replace("/", "~1")
                    pending.append((pointer + "/" + key_pointer, child))
            elif isinstance(item, yaml.SequenceNode):
                pending.extend(
                    (pointer + "/" + str(index), child)
                    for index, child in enumerate(item.value)
                )
        return value, marks
    finally:
        loader.dispose()


def _source_mark(mark, coordinates):
    # PyYAML treats NEL, LS and PS as line breaks. Source locations count only
    # CR and LF, so translate the unchanged code-point offset once at decoding.
    position = coordinates.position(mark.index)
    return yaml.Mark(mark.name, mark.index, position["line"] - 1,
                     position["column"] - 1, mark.buffer, mark.pointer)
