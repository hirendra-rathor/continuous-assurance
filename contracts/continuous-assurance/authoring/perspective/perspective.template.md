# Perspective context template

Workspace preparation supplies `model/corpus-context.yaml`. Add an entry like the following to
its `perspective` collection. Take the area identity and release from the selected manifest.
Preserve the prepared modeler, source binding, and other Perspectives.

```yaml
id: "{{system_namespace}}:{{area_name}}"
title: "{{perspective_title}}"
system: "{{system_id}}"
semantic_area: "area:{{area_name}}"
version: "{{area_version}}"
depends_on: []
```

For each direct dependency, add a `target` naming the consumed Perspective to `depends_on`.
Follow the [context metadata rules](../../corpus-markdown-convention.md#context-metadata) for
publication and the [authoring guide](main.md) for creating Facets.
