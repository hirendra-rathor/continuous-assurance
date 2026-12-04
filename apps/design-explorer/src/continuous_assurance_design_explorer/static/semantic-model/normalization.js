export function areaDisplayLabel(label) {
  return label.replace(/ Semantic Model$/, "");
}

export function isDefinitionNode(node) {
  return ["semantic-area", "facet-kind", "aspect-kind", "concept"].includes(node?.kind);
}

const COLLATOR = new Intl.Collator("en", { numeric: true, sensitivity: "base" });

export function normalizeGraph(payload) {
  const source = payload?.graph || payload?.semantic_model || payload?.index || payload || {};
  const rawAreas = asArray(source.areas);
  const rawNodes = asArray(source.nodes);
  const rawEdges = asArray(source.edges);
  const rawDiagnostics = asArray(source.diagnostics || source.issues);

  const nodes = rawNodes
    .map((node, index) => normalizeNode(node, index))
    .filter((node) => node.id);
  const nodeIds = new Set(nodes.map((node) => node.id));
  const edges = rawEdges
    .map((edge, index) => normalizeEdge(edge, index))
    .filter((edge) => edge.id && edge.source_id && edge.target_id);
  const areas = rawAreas.map((area, index) => normalizeArea(area, index, nodes, edges));
  if (source.kind === "semantic-area-definition-graph") {
    // The transport carries each kind once. Area inspection reuses node details.
    const nodeById = new Map(nodes.map(node => [node.id, node]));
    for (const area of areas) {
      if (!area.definition) continue;
      area.definition = {
        ...area.definition,
        facet_kinds: nodes.filter(node => node.kind === "facet-kind" && node.area_id === area.id).map(facet => ({
          ...facet.details,
          aspects: (facet.details?.aspects || []).map(aspect => nodeById.get(aspect.id)?.details).filter(Boolean),
        })),
        predicates: edges.filter(edge => edge.area_id === area.id && edge.category === "predicate-definition").map(edge => edge.details),
      };
    }
  }
  const knownAreaIds = new Set(areas.map((area) => area.id));

  for (const node of nodes) {
    if (node.area_id && !knownAreaIds.has(node.area_id) && isDefinitionNode(node)) {
      areas.push(
        normalizeArea(
          { id: node.area_id, label: titleCase(node.area_id), path: "", node_ids: [] },
          areas.length,
          nodes,
          edges,
        ),
      );
      knownAreaIds.add(node.area_id);
    }
  }

  const diagnostics = rawDiagnostics.map((diagnostic, index) => normalizeDiagnostic(diagnostic, index));
  const predicates = normalizePredicates(source.predicates, edges);

  return {
    ...source,
    kind: source.kind || "semantic-model-viewer-index",
    areas: areas.sort((left, right) => left.order - right.order || compareText(left.label, right.label)),
    nodes: nodes.sort(compareNodes),
    edges: edges.sort(compareEdges),
    predicates,
    diagnostics,
    stats: source.stats && typeof source.stats === "object" ? source.stats : {},
    nodeIds,
  };
}

function normalizeNode(node, index) {
  const value = node && typeof node === "object" ? node : {};
  const name = stringValue(value.name || value.label || value.handle || value.id);
  const label = stringValue(value.label || value.name || value.handle || value.id);
  const kind = normalizedKind(value.kind || value.node_kind || value.context_status);
  const suppliedAreaId = stringValue(value.area_id || value.area || value.semantic_area);
  const areaId = isDefinitionNode({ kind }) ? suppliedAreaId : "";
  const normalizedSource = normalizeSource(value.source, value.path, value.line);
  const normalizedRawRow = stringValue(value.raw_row || value.authored_row);
  let occurrences = asArray(value.occurrences).map((occurrence) => normalizeOccurrence(occurrence));
  const referencedByAreaId = stringValue(
    value.referenced_by_area_id ||
      value.referenced_by_area ||
      (isDefinitionNode({ kind }) ? "" : suppliedAreaId) ||
      occurrences.find((occurrence) => occurrence.area_id)?.area_id,
  );
  if (
    !isDefinitionNode({ kind }) &&
    occurrences.length === 0 &&
    (normalizedSource.path || normalizedSource.line || normalizedRawRow)
  ) {
    occurrences = [
      {
        relationship_id: "",
        area_id: referencedByAreaId,
        source: normalizedSource,
        raw_row: normalizedRawRow,
      },
    ];
  }
  return {
    ...value,
    id: stringValue(value.id || `node-${index + 1}`),
    area_id: areaId,
    referenced_by_area_id: referencedByAreaId,
    occurrences,
    kind,
    name,
    label: kind === "semantic-area" ? areaDisplayLabel(label) : label,
    handle: stringValue(value.handle),
    definition: stringValue(value.definition || value.identity || value.description),
    constraints: stringValue(value.constraints || value.boundary || value.boundaries),
    treatment: stringValue(value.treatment || value.modeling_treatment),
    source: normalizedSource,
    raw_row: normalizedRawRow,
    _index: index,
  };
}

function normalizeOccurrence(occurrence) {
  const value = occurrence && typeof occurrence === "object" ? occurrence : {};
  const areaId = stringValue(
    value.area_id ||
      value.referenced_by_area_id ||
      value.area ||
      value.semantic_area,
  );
  return {
    ...value,
    relationship_id: stringValue(value.relationship_id || value.authored_id || value.id),
    area_id: areaId,
    referenced_by_area_id: stringValue(value.referenced_by_area_id || areaId),
    endpoint_role: stringValue(value.endpoint_role || value.role),
    expression: stringValue(value.expression || value.endpoint_expression),
    statement: stringValue(value.statement || value.semantic_statement),
    cardinality: stringValue(value.cardinality),
    meaning: stringValue(value.meaning || value.qualifiers || value.description),
    seam: Boolean(value.seam || value.is_seam),
    source: normalizeSource(value.source, value.path, value.line),
    raw_row: stringValue(value.raw_row || value.authored_row),
  };
}

function normalizeEdge(edge, index) {
  const value = edge && typeof edge === "object" ? edge : {};
  const predicate = stringValue(value.predicate || value.relationship || value.predicate_id);
  return {
    ...value,
    id: stringValue(value.id || value.relationship_id || `edge-${index + 1}`),
    relationship_id: stringValue(value.relationship_id || value.authored_id || value.id),
    area_id: stringValue(value.area_id || value.area || value.semantic_area),
    source_id: stringValue(value.source_id || value.source || value.from),
    target_id: stringValue(value.target_id || value.target || value.to),
    predicate,
    predicate_label: stringValue(value.predicate_label || value.label || predicate),
    direction: stringValue(value.direction || "directed").toLowerCase(),
    seam: Boolean(value.seam || value.is_seam),
    statement: stringValue(value.statement || value.semantic_statement),
    cardinality: stringValue(value.cardinality),
    meaning: stringValue(value.meaning || value.qualifiers || value.description),
    source: normalizeSource(value.source_location || value.source_ref || value.source, value.path, value.line),
    raw_row: stringValue(value.raw_row || value.authored_row),
    _index: index,
  };
}

function normalizeArea(area, index, nodes, edges) {
  const value = area && typeof area === "object" ? area : {};
  const id = stringValue(value.id || value.area_id || value.label || `area-${index + 1}`);
  const nodeIds = asArray(value.node_ids).map(stringValue).filter(Boolean);
  const edgeIds = asArray(value.edge_ids).map(stringValue).filter(Boolean);
  return {
    ...value,
    id,
    label: areaDisplayLabel(stringValue(value.label || value.name || titleCase(id))),
    path: stringValue(value.path || value.source_path),
    node_ids: nodeIds.length ? nodeIds : nodes.filter((node) => node.area_id === id).map((node) => node.id),
    edge_ids: edgeIds.length ? edgeIds : edges.filter((edge) => edge.area_id === id).map((edge) => edge.id),
    diagnostic_count: numberValue(value.diagnostic_count),
    order: Number.isFinite(Number(value.order)) ? Number(value.order) : index,
  };
}

function normalizePredicates(rawPredicates, edges) {
  const edgeCounts = new Map();
  for (const edge of edges) {
    const id = edge.predicate || edge.predicate_label || "unclassified";
    edgeCounts.set(id, (edgeCounts.get(id) || 0) + 1);
  }

  const byId = new Map();
  for (const [index, predicate] of asArray(rawPredicates).entries()) {
    const value = typeof predicate === "string" ? { id: predicate, label: predicate } : predicate || {};
    const id = stringValue(value.id || value.predicate || value.name || value.label || `predicate-${index + 1}`);
    byId.set(id, {
      ...value,
      id,
      label: stringValue(value.label || value.name || value.predicate || id),
      direction: stringValue(value.direction || "directed").toLowerCase(),
      count: numberValue(value.count) || edgeCounts.get(id) || 0,
      order: Number.isFinite(Number(value.order)) ? Number(value.order) : index,
    });
  }
  for (const [id, count] of edgeCounts.entries()) {
    if (!byId.has(id)) {
      const edge = edges.find((candidate) => candidate.predicate === id);
      byId.set(id, {
        id,
        label: edge?.predicate_label || id,
        direction: edge?.direction || "directed",
        count,
        order: byId.size,
      });
    }
  }
  return [...byId.values()].sort(
    (left, right) => left.order - right.order || compareText(left.label, right.label),
  );
}

function normalizeDiagnostic(diagnostic, index) {
  if (typeof diagnostic === "string") {
    return {
      id: `diagnostic-${index + 1}`,
      severity: "warning",
      message: diagnostic,
      area_id: "",
      source: { path: "", line: null },
    };
  }
  const value = diagnostic && typeof diagnostic === "object" ? diagnostic : {};
  return {
    ...value,
    id: stringValue(value.id || value.code || `diagnostic-${index + 1}`),
    kind: stringValue(value.kind || value.code),
    severity: stringValue(value.severity || value.level || "warning").toLowerCase(),
    message: stringValue(value.message || value.detail || value.description || value.code),
    detail: stringValue(value.detail),
    area_id: stringValue(value.area_id || value.area),
    relationship_id: stringValue(value.relationship_id),
    source: normalizeSource(value.source, value.path, value.line),
  };
}

function normalizeSource(source, fallbackPath, fallbackLine) {
  if (typeof source === "string") {
    return { path: source, line: numberOrNull(fallbackLine) };
  }
  const value = source && typeof source === "object" ? source : {};
  return {
    ...value,
    path: stringValue(value.path || value.file || fallbackPath),
    line: numberOrNull(value.line ?? value.line_number ?? fallbackLine),
  };
}

function normalizedKind(value) {
  const kind = stringValue(value).toLowerCase();
  if (kind.includes("unresolved")) return "unresolved";
  if (kind.includes("context") || kind.includes("external") || kind.includes("import")) return "context";
  return kind || "concept";
}

export function effectiveNodeAreaId(node) {
  if (!node) return "";
  if (isDefinitionNode(node)) return node.area_id || "";
  return (
    node.referenced_by_area_id ||
    node.occurrences?.find((occurrence) => occurrence.area_id)?.area_id ||
    ""
  );
}

export function compareText(left, right) {
  return COLLATOR.compare(stringValue(left), stringValue(right));
}

function compareNodes(left, right) {
  return (
    (left.order ?? 0) - (right.order ?? 0) ||
    compareText(effectiveNodeAreaId(left), effectiveNodeAreaId(right)) ||
    compareText(left.kind, right.kind) ||
    compareText(left.label, right.label) ||
    compareText(left.id, right.id)
  );
}

function compareEdges(left, right) {
  return (
    compareText(left.area_id, right.area_id) ||
    compareText(left.relationship_id, right.relationship_id) ||
    compareText(left.id, right.id)
  );
}

function titleCase(value) {
  return stringValue(value)
    .replace(/[_-]+/g, " ")
    .replace(/\b\w/g, (character) => character.toUpperCase());
}

function stringValue(value) {
  if (value === null || value === undefined) return "";
  return String(value).trim();
}

function numberValue(value) {
  const result = Number(value);
  return Number.isFinite(result) ? result : 0;
}

function numberOrNull(value) {
  if (value === null || value === undefined || value === "") return null;
  const result = Number(value);
  return Number.isFinite(result) ? result : null;
}

function asArray(value) {
  return Array.isArray(value) ? value : [];
}
