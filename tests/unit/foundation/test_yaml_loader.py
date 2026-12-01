"""Unit-test the shared YAML loader's accepted mappings and parse-error boundary.

File reads preserve bytes and enforce size and type limits. The real safe loader
reports invalid keys and exceeded nesting capacity as YamlLoadError.
The context decoder also preserves source coordinates and strict alias/tag rules.
"""

import pytest
import yaml

from continuous_assurance.yaml_loader import (
    YamlLoadError, decode_context_yaml, load_yaml_bytes, load_trusted_yaml_bytes,
)


def test_nested_mappings_remain_usable():
    assert load_yaml_bytes(b"outer:\n  inner: [a, b]\n") == {"outer": {"inner": ["a", "b"]}}


def test_untrusted_aliases_fail_before_construction(monkeypatch):
    from continuous_assurance.yaml_loader import UntrustedLoader

    monkeypatch.setattr(UntrustedLoader, 'construct_document',
                        lambda *_: pytest.fail('Alias reached construction'))
    with pytest.raises(YamlLoadError, match='YAML aliases are not supported'):
        load_yaml_bytes(b'a: &a [x]\nb: &b [*a, *a]\nc: [*b, *b]\n')


def test_trusted_resources_keep_aliases_but_reject_duplicate_and_merge_keys():
    assert load_trusted_yaml_bytes(b'a: &a [x]\nb: *a\n') == {'a': ['x'], 'b': ['x']}
    for content in (b'a: 1\na: 2\n', b'a: &a {x: 1}\nb: {<<: *a}\n'):
        with pytest.raises(YamlLoadError):
            load_trusted_yaml_bytes(content)


def test_nested_sequences_within_capacity_remain_usable():
    value = load_yaml_bytes(b"[" * 32 + b"value" + b"]" * 32)
    for _ in range(32):
        assert isinstance(value, list) and len(value) == 1
        value = value[0]
    assert value == "value"


def test_exceeded_nesting_capacity_uses_the_yaml_error_boundary():
    with pytest.raises(YamlLoadError, match=r"^YAML nesting exceeds the loader's capacity\.$") as error:
        load_yaml_bytes(b"corpus: " + b"[" * 1000 + b"]" * 1000)
    assert isinstance(error.value.__cause__, RecursionError)


@pytest.mark.parametrize(("content", "message"), [
    (b"a: 1\na: 2\n", "duplicate key"),
    (b"? [a, b]\n: 1\n", "unhashable key"),
    (b"? {a: 1}\n: 2\n", "unhashable key"),
    (b"base: &b {a: 1}\nderived: {<<: *b, c: 2}\n", "YAML merge keys.*not supported"),
    (b"derived: {<<: {a: 1}}\n", "YAML merge keys.*not supported"),
    (b"corpus: [", "expected"),
    (b"\xff", "utf-8"),
])
def test_invalid_mapping_keys_use_the_yaml_error_boundary(content, message):
    with pytest.raises(YamlLoadError, match=message):
        load_yaml_bytes(content)


def test_quoted_merge_spelling_remains_an_ordinary_key():
    assert load_yaml_bytes(b'"<<": value\n') == {"<<": "value"}


@pytest.mark.parametrize("separator", ["\u0085", "\u2028", "\u2029"])
@pytest.mark.parametrize("ending", ["\n", "\r\n", "\r"])
def test_context_marks_follow_original_source_lines(separator, ending):
    text = f'title: "before{separator}after"{ending}value: "x{separator}y"{ending}'
    _, marks = decode_context_yaml(text)
    start, end = marks["/value"]
    assert (start.line, start.column) == (1, 7)
    assert (end.line, end.column) == (1, 12)
    assert text[start.index:end.index] == f'"x{separator}y"'


@pytest.mark.parametrize("text", ["a: &value 1\nb: *value\n", "a: !!str 1\n"])
def test_context_decoder_retains_alias_and_tag_rejection(text):
    with pytest.raises(yaml.YAMLError, match="prohibits aliases and explicit tags"):
        decode_context_yaml(text)


def test_trusted_alias_graph_is_bounded_before_recursive_consumers():
    content = 'a0: &a0 [x]\n' + ''.join(
        f'a{i}: &a{i} [*a{i-1}, *a{i-1}]\n' for i in range(1, 25)
    )
    with pytest.raises(YamlLoadError, match='expanded value exceeds'):
        load_trusted_yaml_bytes(content.encode())


def test_trusted_alias_cycle_is_rejected():
    with pytest.raises(YamlLoadError, match='Circular reference'):
        load_trusted_yaml_bytes(b'a: &a [*a]\n')


@pytest.mark.parametrize('load', [load_yaml_bytes, load_trusted_yaml_bytes])
def test_yaml_composition_stops_at_the_node_limit_before_construction(monkeypatch, load):
    from continuous_assurance import yaml_loader

    monkeypatch.setattr(yaml_loader, 'MAX_YAML_NODES', 8)
    assert load(b'[1, 2, 3, 4, 5, 6, 7]') == list(range(1, 8))
    monkeypatch.setattr(yaml_loader.UniqueKeySafeLoader, 'construct_document',
                        lambda *a: pytest.fail('Oversized structure reached construction'))
    with pytest.raises(YamlLoadError, match='node limit'):
        load(b'[1, 2, 3, 4, 5, 6, 7, 8]')


@pytest.mark.parametrize('load', [load_yaml_bytes, load_trusted_yaml_bytes])
def test_yaml_bytes_are_limited_before_decoding(monkeypatch, load):
    from continuous_assurance import yaml_loader
    from continuous_assurance.repository_files import CaptureLimits

    monkeypatch.setattr(yaml_loader, 'DEFAULT_CAPTURE_LIMITS', CaptureLimits(file_bytes=4))
    assert load(b'true') is True
    with pytest.raises(YamlLoadError, match='byte limit'):
        load(b'false')



@pytest.mark.parametrize('trusted', [False, True])
def test_path_yaml_reads_apply_the_shared_file_limit(tmp_path, trusted):
    from continuous_assurance.yaml_loader import load_yaml, load_trusted_yaml
    from continuous_assurance.repository_files import DEFAULT_CAPTURE_LIMITS

    path = tmp_path / 'large.yaml'
    with path.open('wb') as stream:
        stream.truncate(DEFAULT_CAPTURE_LIMITS.file_bytes + 1)
    with pytest.raises(YamlLoadError, match='byte limit'):
        (load_trusted_yaml if trusted else load_yaml)(path)


def test_path_yaml_reader_rejects_nonregular_inputs():
    import os
    from pathlib import Path
    from continuous_assurance.yaml_loader import load_yaml

    with pytest.raises(YamlLoadError, match='regular file'):
        load_yaml(Path(os.devnull))


def test_yaml_file_bytes_keep_crlf_and_do_not_stop_at_dos_eof(tmp_path):
    from continuous_assurance.yaml_loader import _read_yaml, load_yaml

    path = tmp_path / "settings.yaml"
    raw = b"first: value\r\n\x1aunparsed: tail\r\n"
    path.write_bytes(raw)
    assert _read_yaml(path) == raw
    with pytest.raises(YamlLoadError, match="special characters"):
        load_yaml(path)
