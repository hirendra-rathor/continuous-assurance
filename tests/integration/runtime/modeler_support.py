"""Package/publication fixtures for Agent Tools modeler-selection integration.

The helper repackages example areas while preserving their real policies.
It does not qualify compact or detailed modeling content.
"""

import shutil
import yaml

from .support import BRANCH


def package_publications(inputs, identities=("compact", "detailed")):
    branch = inputs.corpus / BRANCH
    original = list(branch.iterdir())
    for number, identity in enumerate(identities, start=1):
        package = inputs.tooling / "modelers" / identity
        package.mkdir(parents=True, exist_ok=True)
        if identity != "compact":
            shutil.copytree(inputs.tooling / "modelers/compact/semantic-areas", package / "semantic-areas")
        (package / "modeler.yaml").write_text(yaml.safe_dump({
            "schema": "https://hirendra-rathor.github.io/continuous-assurance/schema/modeler",
            "id": identity, "revision": number,
        }))
        publication = branch / identity
        publication.mkdir()
        for path in original:
            if path.is_dir():
                shutil.copytree(path, publication / path.name)
            else:
                shutil.copyfile(path, publication / path.name)
        context_path = publication / "model/corpus-context.yaml"
        context = yaml.safe_load(context_path.read_text())
        context.update(modeler={"id": identity, "revision": number},
                       corpus=f"corpus:{identity}", )
        context_path.write_text(yaml.safe_dump(context))
        (publication / "review").mkdir()
        (publication / "review/result.md").write_text(f"# {identity} review evidence\n")
    for path in original:
        if path.is_dir():
            shutil.rmtree(path)
        else:
            path.unlink()
    if "compact" not in identities:
        shutil.rmtree(inputs.tooling / "modelers/compact")
    record = inputs.corpus / "repositories/modeled/repository.yaml"
    value = yaml.safe_load(record.read_text())
    value["monitoring"]["ref"][0]["modelers"] = list(identities)
    record.write_text(yaml.safe_dump(value))
    inputs.commit()
    return inputs
