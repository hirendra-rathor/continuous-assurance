"""Write historical report bytes for offline measurement reader tests.

This fixture is deliberately not a supported authoring protocol. The model lifecycle
commands write the current validation result to `validation.yaml`.
"""
from hashlib import sha256
import json
from uuid import uuid4


def publish_report(corpus, report):
    path = corpus / "validation" / uuid4().hex / "report.json"
    path.parent.mkdir(parents=True)
    path.write_text(json.dumps(report, sort_keys=True))
    return path, {"kind": "validation-reference", "report": path.relative_to(corpus).as_posix(),
                  "sha256": sha256(path.read_bytes()).hexdigest()}
