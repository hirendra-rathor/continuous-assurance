"""Qualify source_layouts selection from captured entrypoint metadata.

These package tests use the real context, manifest, and layout schemas. They
verify explicit version selection, source Repository association, and stable
rejection diagnostics before reading members, without
changing production loader behavior or migrating maintained source packages.
"""

import pytest
import yaml

from continuous_assurance.source_layouts import (
    LayoutSelectionError, inspect_tree, read_members, select_layout,
)
from continuous_assurance.source_models import CapturedFile, FileSelection
from tools.yaml_loader import load_yaml


@pytest.fixture(params=["corpus-context", "semantic-area"])
def entrypoint(repository, request):
    if request.param == "corpus-context":
        payload = load_yaml(repository / 'contracts/continuous-assurance/examples/model-workspace/context.yaml')
        path = "model/corpus-context.yaml"
    else:
        payload = load_yaml(repository / "modelers/compact/semantic-areas/architecture/manifest.yaml")
        path = "semantic-areas/architecture/manifest.yaml"
    return path, payload


def captured(path, payload):
    return CapturedFile(FileSelection("repo:fixture", path), yaml.safe_dump(payload).encode())


def test_metadata_selects_the_family_and_layout_version(repository, entrypoint):
    path, payload = entrypoint
    layout = select_layout(repository, captured(path, payload))
    expected = "corpus-layout" if path.startswith("model/") else "semantic-area-layout"
    assert layout["id"] == expected
    assert layout["version"] == payload["layout_version"]


@pytest.mark.parametrize('version, code', [
    (None, 'layout.metadata-invalid'),
    ('invalid', 'layout.metadata-invalid'),
    (1, 'layout.metadata-invalid'),
    ('0.0.1', 'layout.version-unsupported'),
    ('0.9.0', 'layout.version-unsupported'),
    ('9.0.0', 'layout.version-unsupported'),
    ('1.0.0', 'layout.version-unsupported'),
])
def test_invalid_or_unsupported_version_is_not_inferred(repository, entrypoint, version, code):
    path, payload = entrypoint
    payload['layout_version'] = version
    source = captured(path, payload)
    with pytest.raises(LayoutSelectionError) as failure:
        select_layout(repository, source)
    assert failure.value.code == code
    assert failure.value.source == source.source


def test_filesystem_context_selects_its_published_layout(repository):
    payload = load_yaml(
        repository / 'contracts/continuous-assurance/examples/model-workspace/context.yaml'
    )
    layout = select_layout(repository, captured('model/corpus-context.yaml', payload))
    assert layout['version'] == '0.8.0'
    assert layout['tree']['path'] == 'model'


def test_missing_version_does_not_fall_back_to_other_metadata(repository, entrypoint):
    path, payload = entrypoint
    del payload['layout_version']
    with pytest.raises(LayoutSelectionError) as failure:
        select_layout(repository, captured(path, payload))
    assert failure.value.code == 'layout.version-missing'


@pytest.mark.parametrize('content', [
    b'\xff', b'[]', b'{}', b'schema: []', b'schema: invented',
    b'schema: one\nschema: two',
])
def test_unusable_entrypoint_stops_selection(repository, content):
    source = CapturedFile(FileSelection('repo:fixture', 'context.yaml'), content)
    with pytest.raises(LayoutSelectionError) as failure:
        select_layout(repository, source)
    assert failure.value.code == 'layout.metadata-invalid'


def test_selection_validates_other_context_fields(repository, entrypoint):
    path, payload = entrypoint
    payload['unknown_field'] = True
    with pytest.raises(LayoutSelectionError) as failure:
        select_layout(repository, captured(path, payload))
    assert failure.value.code == 'layout.metadata-invalid'


def test_unsupported_layout_is_rejected_before_applying_current_metadata_shape(repository, entrypoint):
    path, payload = entrypoint
    # A different layout may have different required fields as well as this version.
    payload = {'schema': payload['schema'], 'layout_version': '9.0.0', 'changed_shape': True}
    with pytest.raises(LayoutSelectionError) as failure:
        select_layout(repository, captured(path, payload))
    assert failure.value.code == 'layout.version-unsupported'


def test_declared_selection_drives_standalone_reading(repository, tmp_path):
    context = load_yaml(repository / 'contracts/continuous-assurance/examples/model-workspace/context.yaml')
    source = captured('model/corpus-context.yaml', context)
    root = tmp_path / 'model'
    facet = root / 'architecture/service/queue.md'
    facet.parent.mkdir(parents=True)
    facet.write_text('# Queue\n\n## Responsibility\n\n### Summary\n\nAccept work.\n\n### Evidence\n\nNo evidence supplied.\n')
    (root / 'corpus-context.yaml').write_bytes(source.content)
    (root / 'source.yaml').write_bytes((repository / 'contracts/continuous-assurance/examples/model-workspace/source.yaml').read_bytes())
    corpus = select_layout(repository, source)
    manifest = load_yaml(repository / 'modelers/compact/semantic-areas/architecture/manifest.yaml')
    area = select_layout(repository, captured('manifest.yaml', manifest))
    inventory = inspect_tree(corpus, tmp_path)
    result = read_members(repository, corpus, tmp_path, inventory, facet_grammar=area['markdown']['facet'])
    assert not result['diagnostics']
    assert [record['entity'] for record in result['records']] == ['facet', 'aspect', 'field']
