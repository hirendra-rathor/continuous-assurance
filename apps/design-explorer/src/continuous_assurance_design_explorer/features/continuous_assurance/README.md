# Design Explorer Corpus Readers

This feature presents captured corpus knowledge through Perspective navigation,
Facet articles, supporting documents, diagrams, connected views, and the System Map.

| Source | Purpose |
| --- | --- |
| [api.py](api.py) | Supported feature routes and request adaptation. |
| [reading.py](reading.py), [reading_queries.py](reading_queries.py) | Page construction and bounded graph queries. |
| [reading_content.py](reading_content.py), [reading_markdown.py](reading_markdown.py) | Captured documents, links, and article structure. |
| [connected.py](connected.py) | Connection and question pages. |
| [system_map.py](system_map.py) | Captured inventory and map responses. |
| [rendering.py](rendering.py) | Markdown presentation and HTML filtering. |

Required behavior is specified in [corpus reading](../../../../design/corpus-reading.md),
[snapshot loading](../../../../design/workspace-snapshots.md), and the
[System Map](../../../../design/system-map.md). The
[OpenAPI contract](../../resources/continuous-assurance-api.openapi.yaml)
defines selectors and response shapes. Use
[Design Explorer operations](../../../../operations.md) to run the application.
