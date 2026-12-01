# Semantic Area Explorer

This feature adapts reusable Semantic Area definitions and explanation diagrams
for Design Explorer without requiring a corpus.

| Source | Purpose |
| --- | --- |
| [config.py](config.py), [catalog.py](catalog.py) | Configured definitions, navigation, and availability. |
| [graph.py](graph.py), [review_document.py](review_document.py) | Definition graph and review transport. |
| [explanation_sources.py](explanation_sources.py) | Captured explanation catalog and links. |
| [explanation_graphs.py](explanation_graphs.py) | Diagram and article presentation. |

Use [design.md](design.md) for required behavior and
[component-design.mmd](component-design.mmd) for its current implementation view.
[Design Explorer operations](../../../../operations.md#explore-model-definitions)
explain how to open and navigate the explorer.
