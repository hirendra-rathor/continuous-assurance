"""Exercise the lens policy and exchange rules through accepted inputs and rejection codes.

These checks use real schemas without corpus compilation. Maintained-predicate
meaning and dynamic corpus behavior are tested at the integration boundary.
"""

from copy import deepcopy
from pathlib import Path

import pytest
import yaml

from continuous_assurance.contract_validation.schemas import validate_payload
from continuous_assurance.corpus_lenses import LensError
from continuous_assurance.corpus_lenses.policy import load_policy


pytestmark = pytest.mark.contract

ROOT = Path(__file__).resolve().parents[3]


@pytest.mark.parametrize("fault", ["missing", "syntax", "duplicate", "reference", "empty-predicates", "inventory"])
def test_unusable_policy_fails_before_querying(tmp_path, fault):
    path = tmp_path / "policy.yaml"
    value = yaml.safe_load((ROOT / "contracts/continuous-assurance/lenses.yaml").read_text())
    if fault == "duplicate":
        value["lenses"].append(deepcopy(value["lenses"][0]))
    elif fault == "reference":
        value["lenses"][0]["categories"] = ["content-reference"]
    elif fault == "empty-predicates":
        value["lenses"][0]["predicates"] = []
    elif fault == "inventory":
        value["lenses"][0]["facets"] = ["hard-coded"]
    if fault != "missing":
        path.write_text("bad: [" if fault == "syntax" else yaml.safe_dump(value))
    with pytest.raises(LensError) as error:
        load_policy(ROOT, path)
    assert error.value.code == "invalid-lens-policy"


def test_default_policy_has_five_supported_questions_and_no_instance_selectors():
    definitions = load_policy(ROOT)
    assert len(definitions) == 5
    assert next(d.title for d in definitions if d.id == "what-verifies-this") == "What tests target this?"
    assert {d.id: tuple(d.predicates) for d in definitions} == {
        "what-does-this-depend-on": ("depends-on",),
        "what-depends-on-this": ("depends-on",),
        "how-is-this-realized": ("subsystem-design:contributes-to-required-capability",),
        "what-verifies-this": ("verification:targets-for-testing",),
        "what-could-be-affected": ("depends-on",),
    }
    assert all(set(d.to_payload()) == {"id", "title", "direction", "predicates", "categories"} for d in definitions)


@pytest.mark.parametrize("change", [{"aggregate": "yes"}, {"max_work": True}, {"max_work": 0},
    {"limit": 201}, {"focus": "unqualified"}, {"support_limit": 2001}, {"cursor": "x" * 4097}])
def test_lens_requests_share_graph_limits_and_identity_grammar(change):
    schema = yaml.safe_load((ROOT / "contracts/continuous-assurance/schemas/lens-query.schema.yaml").read_text())
    assert validate_payload(ROOT, "lens-query", schema["examples"][0]) == []
    assert validate_payload(ROOT, "lens-query", {**schema["examples"][0], **change})
