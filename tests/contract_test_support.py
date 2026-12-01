"""Shared examples, source builders, and Git setup for contract tests.

Compiler integration fixtures commit disposable corpora with a consistent local
identity and no dependency on the user's signing setup. YAML writers emit explicit
values even when fixture objects share containers. Design Explorer and CLI qualification
also share complete repository-state capture.
"""

import json
import re
from pathlib import Path
import subprocess

import yaml

EXAMPLE_AREAS = ("domain", "architecture")
ROOT = Path("contracts/continuous-assurance/examples/corpus/semantic-areas")
AUTHORING = Path("contracts/continuous-assurance/authoring")
FENCE = re.compile(r"(?m)^```corpus\n(.*?)^```$", re.S)


def run_git(repository, *arguments):
    return subprocess.check_output(
        ["git", "-C", str(repository), "-c", "commit.gpgsign=false", *arguments],
        stderr=subprocess.PIPE,
        text=True,
    ).strip()


def initialize_git_repository(repository):
    for arguments in (
        ("init", "-b", "main"),
        ("config", "user.name", "Compiler Test"),
        ("config", "user.email", "compiler@example.invalid"),
        ("add", "."),
        ("commit", "-m", "Compiler fixture"),
    ):
        run_git(repository, *arguments)


def corpus_state(inputs):
    """Include worktree bytes, index entries, and refs so reads cannot hide writes."""
    return (
        {str(p.relative_to(inputs.corpus)): p.read_bytes()
         for p in inputs.corpus.rglob("*")
         if p.is_file() and ".git" not in p.relative_to(inputs.corpus).parts},
        inputs.git("rev-parse", "HEAD"),
        inputs.git("status", "--porcelain=v1", "--untracked-files=all", "-z"),
        inputs.git("ls-files", "--stage", "-z"),
        inputs.git("show-ref"),
    )


MODEL = """# Example Semantic Model

## Value Definitions

### example:availability

| Value | Meaning |
| --- | --- |
| `"available"` | The resource can serve a request. |
| `"unavailable"` | The resource cannot serve a request. |
"""


MARKDOWN = "# Queue\n\n## Choice\n\n```corpus\nform: aspect\nencoding: section\nid: queue-system:architecture:decision/queue-capacity:choice\naspect_kind: architecture:decision:choice\nowner: queue-system:architecture:decision/queue-capacity\ncontent: {choice: bounded}\nevidence: []\n```\n"


def span(start_line, start_column, end_line, end_column):
    return {
        "start": {"line": start_line, "column": start_column},
        "end": {"line": end_line, "column": end_column},
    }


def write_manifest(root, manifest):
    (root / "manifest.yaml").write_text(yaml.safe_dump(json.loads(json.dumps(manifest)), sort_keys=False))


def codes(errors):
    return [error["code"] for error in errors]


def structural_payload(repository):
    """Capture populated templates at their modeled paths and include context."""
    from continuous_assurance.source_models import CapturedFile, FileSelection
    from continuous_assurance.corpus_sources import LoadedSources
    from continuous_assurance.repository_sources.models import ResolvedArea
    from continuous_assurance.corpus_markdown import parse_sources
    from tools.yaml_loader import load_yaml

    placements = {
        "architecture/representation-profile/subsystem-record.template.md": "architecture/subsystem/queue.md",
        "architecture/representation-profile/decision-record.template.md": "architecture/decision/queue-capacity.md",
        "domain/representation-profile/lifecycle.template.md": "domain/lifecycle/work-retry.md",
    }
    context = FileSelection("repo:corpus", "corpus-context.yaml")
    files = [
        CapturedFile(
            context,
            (repository / ROOT.parent / "corpus-context.yaml").read_bytes(),
            frozenset({"system-context"}),
        )
    ]
    for name, role in (("source.yaml", "model-source"), ("source-references.yaml", "source-references")):
        files.append(CapturedFile(FileSelection("repo:corpus", name),
                                 (repository / ROOT.parent / name).read_bytes(), frozenset({role})))
    shared = FileSelection("repo:semantic-areas", "example-fields.profile.md")
    files.append(CapturedFile(shared, (repository / ROOT / shared.path).read_bytes(), frozenset({"profile"})))
    for path, destination in placements.items():
        files.append(
            CapturedFile(
                FileSelection("repo:corpus", destination),
                (repository / ROOT.parent / "model" / destination).read_bytes(),
            )
        )
    areas, registries = [], []
    for area in EXAMPLE_AREAS:
        manifest = load_yaml(repository / ROOT / area / "manifest.yaml")
        manifest_path = FileSelection("repo:semantic-areas", f"{area}/manifest.yaml")
        files.append(
            CapturedFile(
                manifest_path,
                (repository / ROOT / area / "manifest.yaml").read_bytes(),
                frozenset({"manifest"}),
            )
        )
        model = FileSelection(
            "repo:semantic-areas", f"{area}/semantic-model.md"
        )
        registries.append(model)
        files.append(
            CapturedFile(
                model,
                (repository / ROOT / area / "semantic-model.md").read_bytes(),
                frozenset({"model"}),
            )
        )
        members = [(manifest["model"]["path"], model), (manifest["shared_profile"]["path"], shared)]
        for binding in [manifest["profile"], *manifest["templates"]]:
            source = FileSelection(
                "repo:semantic-areas", f"{area}/{binding['path']}"
            )
            members.append((binding["path"], source))
            files.append(
                CapturedFile(
                    source,
                    (repository / ROOT / area / binding["path"]).read_bytes(),
                    frozenset({"profile"}),
                )
            )
        areas.append(
            ResolvedArea(
                manifest["id"],
                manifest["version"],
                manifest_path,
                definition=manifest,
                model=model,
                members=tuple(members),
            )
        )
    loaded = LoadedSources(
        (("repo:corpus", "a" * 40),),
        tuple(files),
        tuple(areas),
        tuple(registries),
        (),
        systems=(context,),
        local_repositories=("repo:semantic-areas",),
    )
    payload, errors = parse_sources(loaded)
    assert errors == []
    return payload, loaded.corpus_files, {area.id: area for area in areas}


def model_registry_records(repository, payload, area_id, version="0.2.0"):
    from continuous_assurance.source_markdown import parse_document
    from continuous_assurance.source_models import CapturedFile, FileSelection
    from continuous_assurance.semantic_areas.value_sets import project_value_sets
    from continuous_assurance.semantic_areas.model_definitions import (
        read_model_definition,
    )

    records, errors = project_value_sets(repository, payload["documents"][0], area_id)
    assert errors == []
    document = payload["documents"][0]
    model, errors = read_model_definition(
        parse_document(
            CapturedFile(FileSelection(**document["source"]), document["text"].encode())
        ),
        area_id=area_id,
        version=version,
        tooling_root=repository,
    )
    assert errors == [], errors
    return records + [
        p.registry_record(identity) for identity, p in model.predicates.items()
    ]


def structural_graph(repository):
    from continuous_assurance.contract_validation.corpus.structural import decode_corpus

    payload, files, bindings = structural_payload(repository)
    declarations, errors = decode_corpus(
        repository, payload, corpus_files=files, area_bindings=bindings
    )
    assert errors == []
    nodes, claims, registries = [], [], []
    for declaration in declarations:
        value = dict(declaration.value)
        form = value.pop("form")
        value["location"] = declaration.location
        if form == "relationship":
            claims.append(value)
        else:
            if form != "node":
                value["node_kind"] = form
            nodes.append(value)
    for area in payload["inputs"]["areas"]:
        document = next(
            d
            for d in payload["documents"]
            if d["source"]["path"]
            == area["manifest"]["path"].replace("manifest.yaml", "semantic-model.md")
        )
        registries.extend(
            model_registry_records(
                repository, {**payload, "documents": [document]}, area["id"]
            )
        )
    return dict(
        schema="https://hirendra-rathor.github.io/continuous-assurance/schema/graph-facts",
        inputs=payload["inputs"],
        complete=True,
        nodes=nodes,
        claims=claims,
        structural_edges=[],
        content_references=[],
        registries=registries,
    )
