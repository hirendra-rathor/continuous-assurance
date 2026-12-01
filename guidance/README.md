# Shared Guidance

Shared guidance contains instructions deliberately shared across workflows.
The workflow-development workflows used to create, review, and maintain
workflows and those shared components at scale live under
[`modeler-factory/`](../modeler-factory/README.md).

It is not a collection of every reusable workflow. A workflow that repeatedly
produces or reviews domain artifacts remains an artifact workflow.

## Contents

- [Software system language](software-system-language.md) orients system
  explanations through six perspectives and their relationships.
- [Using system models](using-system-models.md) guides evidence gathering and
  explanations that combine a model with source investigation.

- [Product documentation](product-documentation.md) governs retained product
  specifications, component requirements, operating procedures, and diagrams.
- [Readable technical prose](readable-technical-prose.md) supplies the common
  writing rules for artifacts and Human-facing messages.
- [Semantic modeling language](semantic-modeling-language.md) guides the prose
  used to construct, revise, and review corpus Facets.
- `guidance/foundations/` contains semantically named shared
  foundations for repository invariants, lifecycle governance, modeling, and
  representation quality. Its `foundation-routing.md`
  file describes their responsibilities and selects the smallest applicable
  set.
- `guidance/preferences/` contains routed engineering defaults for
  choices that governing foundations and more-specific contracts leave open.
- `guidance/context-and-impact.md` governs context and impact
  analysis using code consumers and whole-area Semantic Area dependencies.
- `guidance/workflow-and-domain-artifact-dimensions.md` defines
  workflow responsibility, domain-artifact level, execution mode, and delivery
  form.
