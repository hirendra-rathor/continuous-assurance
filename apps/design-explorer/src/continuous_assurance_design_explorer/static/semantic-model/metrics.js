import { isDefinitionNode } from "./normalization.js";
export function diagnosticCountsByArea(graph) {
  const counts = new Map();
  for (const diagnostic of graph.diagnostics) {
    if (diagnostic.area_id) {
      counts.set(
        diagnostic.area_id,
        (counts.get(diagnostic.area_id) || 0) + 1,
      );
    }
  }
  return counts;
}

export function diagnosticsForArea(graph, areaId) {
  return graph.diagnostics.filter(
    (diagnostic) => diagnostic.area_id === areaId,
  );
}

export function areaDefinitionCount(graph, areaId) {
  return graph.nodes.filter(
    (node) => node.area_id === areaId && isDefinitionNode(node),
  ).length;
}

export function areaRelationshipCount(graph, areaId) {
  const identifiers = new Set(
    graph.edges
      .filter((edge) => edge.area_id === areaId)
      .map((edge) => edge.relationship_id || edge.id),
  );
  for (const diagnostic of graph.diagnostics) {
    if (
      diagnostic.area_id === areaId &&
      diagnostic.relationship_id
    ) {
      identifiers.add(diagnostic.relationship_id);
    }
  }
  return identifiers.size;
}
