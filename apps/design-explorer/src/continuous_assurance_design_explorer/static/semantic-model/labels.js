import { isDefinitionNode } from "./normalization.js";
import { effectiveNodeAreaId } from "./model.js";
import { state } from "./state.js";

export function nodeTypeLabel(node) {
  if (node?.kind === "unresolved") return "Unresolved endpoint";
  if (node?.kind === "context") return "Context endpoint";
  return { "semantic-area": "Semantic area", "facet-kind": "Topic type", "aspect-kind": "Section type" }[node?.kind] || "Definition";
}

export function nodeAccessibilityLabel(node) {
  const label = node?.label || node?.name || node?.id || "unnamed";
  const type = nodeTypeLabel(node);
  const area = state.indexes.areas.get(effectiveNodeAreaId(node));
  if (isDefinitionNode(node)) {
    return `${type} ${label}${area ? `, semantic area ${area.label}` : ""}`;
  }
  return `${type} ${label}${area ? `, referenced by ${area.label}` : ""}`;
}

export function relationshipAriaLabel(edge) {
  const source = state.indexes.nodes.get(edge.source_id);
  const target = state.indexes.nodes.get(edge.target_id);
  const sourceLabel = source
    ? `${nodeTypeLabel(source)} ${source.label || source.name || source.id}`
    : edge.source_id;
  const targetLabel = target
    ? `${nodeTypeLabel(target)} ${target.label || target.name || target.id}`
    : edge.target_id;
  return (
    `${sourceLabel} ${edge.predicate_label || edge.predicate} ${targetLabel}`
  );
}
