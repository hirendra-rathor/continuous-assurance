# Design Explorer

Design Explorer is the local, read-only application for browsing modeled systems
in the workspace selected for a source clone and exploring reusable Semantic Area definitions. The
root Python project packages `continuous_assurance_design_explorer` together with the
shared `continuous_assurance` core.

## Source Layout

Paths are relative to this application directory.

| Path | Purpose |
| --- | --- |
| `src/continuous_assurance_design_explorer/runtime.py` | Fixed source workspace and request handling. |
| `src/continuous_assurance_design_explorer/snapshots.py` | Shared Corpus Runtime specialization that constructs Design Explorer readers. |
| `src/continuous_assurance_design_explorer/corpus.py` | Presentation of model capture and validation evidence. |
| `src/continuous_assurance_design_explorer/server.py` | HTTP server and application composition. |
| `src/continuous_assurance_design_explorer/features/continuous_assurance/` | Corpus browsing, reading, and connected views. |
| `src/continuous_assurance_design_explorer/features/semantic_areas/` | Reusable definition exploration. |
| `src/continuous_assurance_design_explorer/resources/` | Packaged navigation order and API contracts. |
| `src/continuous_assurance_design_explorer/static/` | Browser assets shared by the application. |
| `design/` | Component requirements and durable review diagrams. |
| `tests/` | Application, browser, lifecycle, and packaging checks. |

The retained historical single-model viewers are outside this application.

## Design And Contracts

| Review concern | Reference |
| --- | --- |
| Browser handoff and authorized workspace access | [Session requirements](design/workspace-snapshots.md#access-from-a-browser-or-http-client) and [launch sequence](design/browser-session.mmd) |
| Snapshot loading and reader lifetime | [Workspace snapshots](design/workspace-snapshots.md) and [flow diagram](design/workspace-snapshots.mmd) |
| Perspective, Facet, and connected views | [Corpus reading](design/corpus-reading.md) and [flow diagram](design/corpus-reading.mmd) |
| System map interactions | [System map](design/system-map.md) and [navigation diagram](design/system-map-navigation.mmd) |
| Corpus reader HTTP request and response schemas | [OpenAPI contract](src/continuous_assurance_design_explorer/resources/continuous-assurance-api.openapi.yaml) |
| Definition explorer requirements and APIs | [Semantic Area feature](src/continuous_assurance_design_explorer/features/semantic_areas/design.md) |

The linked diagrams depict current behavior under their accompanying requirements.

For startup, refresh, and recovery, use the [operating procedures](operations.md).
Development instructions and required checks are in [AGENTS.md](AGENTS.md).
