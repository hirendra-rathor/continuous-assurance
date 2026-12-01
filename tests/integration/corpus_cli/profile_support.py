"""Bounded profile extensions for compiler, reader, and MCP integration tests.

The independent queue example supplies the area contracts and shared policies.
One nested object adds H6 headings, typed tables, and references so generic
representation behavior does not depend on a particular modeler implementation.
"""

import shutil

import pytest

from continuous_assurance.corpus_markdown.section_content import without_declarations


EXTENSION = """<!--
Failure handling for the selected boundary.

Type: object
-->
#### Failure And Recovery

Failures retain their cause.

<!--
The retry decision.

Type: object
-->
##### Retry Policy

Transient failures can be retried.

<!--
Whether retries are enabled.

Type: boolean
-->
###### Enabled

false

<!--
Checks of the selected boundary.

Type: object
Content: records
Column.label.Type: string
Column.enabled.Type: boolean
Column.target.Type: reference
Column.target.Target: aspect
-->
#### Check Results

The first paragraph explains the checks.

The second paragraph records their scope.

| Label | Enabled | Target |
| --- | --- | --- |
| Boundary | false | [This account](corpus:/architecture/subsystem/queue.md#boundary) |

"""


@pytest.fixture
def profile_inputs(compilation_inputs, repository):
    scenario = compilation_inputs
    template = scenario.tooling / "modelers/compact/semantic-areas/architecture/representation-profile/subsystem-record.template.md"
    text = template.read_text()
    marker = "<!--\nWork outside that boundary"
    assert marker in text
    text = text.replace(marker, "<!--\nNested reading and validation probe.\n\nType: object\nRequired: true\n-->\n### Details\n\n" + EXTENSION + marker, 1)
    template.write_text(text)
    # This fixture extends the independent example contract. Keep its field
    # inventory aligned; shared validation owns the nested typed representation.
    policy = scenario.tooling / "modelers/compact/semantic-areas/architecture/validation-policy/graph.rego"
    policy.write_text(policy.read_text().replace('{"scope", "excludes"}',
                                                '{"scope", "excludes", "details"}'))
    facet = scenario.corpus / "architecture/subsystem/queue.md"
    facet.write_text(facet.read_text().replace("### Excludes", "### Details\n\n" + without_declarations(EXTENSION) + "### Excludes", 1))
    policies = "contracts/continuous-assurance/validation-policy"
    shutil.copytree(repository / policies, scenario.tooling / policies)
    scenario.commit()
    return scenario


@pytest.fixture
def structured_inputs(profile_inputs):
    """Two subjects with the same nested representation and distinct source text."""
    inputs = profile_inputs
    first = inputs.corpus / "architecture/subsystem/queue.md"
    second = first.with_name("ledger.md")
    second.write_text(first.read_text().replace("# Queue subsystem", "# Ledger subsystem")
                      .replace("Failures retain their cause.", "Missing evidence remains unknown."))
    inputs.commit()
    return inputs
