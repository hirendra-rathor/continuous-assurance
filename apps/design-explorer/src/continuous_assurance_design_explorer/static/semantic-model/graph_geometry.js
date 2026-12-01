import {
  edgeGeometry as coreEdgeGeometry,
  edgeLabelMetrics as coreEdgeLabelMetrics,
  graphBounds as coreGraphBounds,
  parallelOffsets as coreParallelOffsets,
} from "/graph-core/geometry.js";
import { NODE_SIZE, truncate, FACET_HEADER, INTERNAL_ROW_HEIGHT } from "./layout_primitives.js";
import { compareText } from "./model.js";

export { NODE_SIZE } from "./layout_primitives.js";

const LABEL_MAX_WIDTH = 208;

const geometryOptions = Object.freeze({
  nodeSize: NODE_SIZE,
  edgeLabel: semanticEdgeLabel,
  labelMaxLength: 32,
  labelMaxWidth: LABEL_MAX_WIDTH,
  labelMinWidth: 58,
  labelHeight: 21,
});

export function edgeGeometry(edge, positions, parallel, sizes = new Map()) {
  if (Number.isInteger(edge.internal_index)) {
    const point = positions.get(edge.source_id), size = sizes.get(edge.source_id);
    if (!point || !size) return null;
    return { internal: true, d: "", label: {
      x: point.x + size.width / 2,
      y: point.y + FACET_HEADER + INTERNAL_ROW_HEIGHT * (edge.internal_index + 0.5),
    } };
  }
  const geometry = coreEdgeGeometry(
    coreEdge(edge),
    positions,
    parallel,
    { ...geometryOptions, nodeSizeFor: id => sizes.get(id) },
  );
  if (!geometry) return null;
  return {
    ...geometry,
    d: geometry.d,
    label: {
      x: geometry.label.x,
      y: geometry.label.y,
    },
  };
}

export function parallelOffsets(edges) {
  return coreParallelOffsets(
    edges.map(coreEdge),
    {
      ...geometryOptions,
      compareEdges: compareSemanticEdges,
    },
  );
}

export function edgeLabelMetrics(edge) {
  return coreEdgeLabelMetrics(
    coreEdge(edge),
    geometryOptions,
  );
}

export function graphBounds(nodes, positions, frames, routes = new Map()) {
  return coreGraphBounds(nodes, positions, frames, routes, {
    nodeSize: NODE_SIZE,
    minimumPadding: 220,
    minimumWidth: 640,
    minimumHeight: 420,
  });
}

function coreEdge(edge) {
  return {
    ...edge,
    source: edge.source_id,
    target: edge.target_id,
  };
}

function semanticEdgeLabel(edge) {
  const label = edge.predicate_label || edge.predicate || edge.relationship_id || edge.id;
  if (edge.derived) {
    const suffix = ` · ${edge.original_edge_ids.length} derived`;
    return `${truncate(label, geometryOptions.labelMaxLength - suffix.length)}${suffix}`;
  }
  return truncate(
    label,
    32,
  );
}

function compareSemanticEdges(left, right) {
  return (
    compareText(
      left.relationship_id || left.id,
      right.relationship_id || right.id,
    )
    || compareText(left.predicate, right.predicate)
    || compareText(left.id, right.id)
  );
}
