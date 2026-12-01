import { isDefinitionNode } from "./normalization.js";
import { effectiveNodeAreaId } from "./normalization.js";

export const EXTERNAL_CONTEXT_REGION_ID = "__external_unresolved_context__";
const AREA_CONTEXT_REGION_PREFIX = "__one_hop_context__:";

export function areaContextRegionId(areaId) {
  return `${AREA_CONTEXT_REGION_PREFIX}${areaId}`;
}

export function indexes(graph) {
  return {
    areas: new Map(graph.areas.map((area) => [area.id, area])),
    nodes: new Map(graph.nodes.map((node) => [node.id, node])),
    edges: new Map(graph.edges.map((edge) => [edge.id, edge])),
    predicates: new Map(
      graph.predicates.map((predicate) => [predicate.id, predicate]),
    ),
  };
}

export function aspectOwners(graph) {
  const owners = new Map();
  for (const node of graph.nodes) {
    if (node.kind !== "facet-kind") continue;
    for (const aspect of node.details?.aspects || []) owners.set(aspect.id, node.id);
  }
  for (const edge of graph.edges) {
    if (edge.predicate === "definition:permits") owners.set(edge.target_id, edge.source_id);
  }
  return owners;
}

export function visibleModel(graph, state) {
  const activeAreas = new Set(state.activeAreas);
  const nodeMap = new Map(graph.nodes.map((node) => [node.id, node]));
  const owners = aspectOwners(graph);

  const sourceEdges = graph.edges.filter(
    (edge) =>
      activeAreas.has(edge.area_id) &&
      edge.predicate !== "definition:defines" && edge.predicate !== "definition:permits" &&
      nodeMap.has(edge.source_id) &&
      nodeMap.has(edge.target_id),
  );
  const nodeIds = new Set(
    graph.nodes
      .filter(
        (node) =>
          activeAreas.has(node.area_id) && isDefinitionNode(node),
      )
      .map((node) => node.id),
  );
  for (const edge of sourceEdges) {
    nodeIds.add(edge.source_id);
    nodeIds.add(edge.target_id);
  }

  // Context endpoints keep their owning containers even when their area is hidden.
  for (const id of [...nodeIds]) {
    if (owners.has(id)) nodeIds.add(owners.get(id));
    const areaId = nodeMap.get(id)?.area_id;
    if (nodeMap.has(areaId)) nodeIds.add(areaId);
  }
  const collapsed = state.collapsedFacets || new Set();
  const endpoint = id => collapsed.has(owners.get(id)) ? owners.get(id) : id;
  const derived = new Map();
  const edges = [];
  for (const edge of sourceEdges) {
    const source = endpoint(edge.source_id), target = endpoint(edge.target_id);
    if (source === edge.source_id && target === edge.target_id) {
      edges.push(edge);
      continue;
    }
    const key = JSON.stringify([edge.area_id, edge.predicate, source, target]);
    if (!derived.has(key)) derived.set(key, {
      ...edge, id: `rollup:${key}`, source_id: source, target_id: target,
      category: "derived-relationship", derived: true, original_edge_ids: [],
    });
    derived.get(key).original_edge_ids.push(edge.id);
  }
  edges.push(...derived.values());
  const internalCounts = new Map();
  for (const edge of derived.values()) {
    if (edge.source_id !== edge.target_id) continue;
    edge.internal_index = internalCounts.get(edge.source_id) || 0;
    internalCounts.set(edge.source_id, edge.internal_index + 1);
  }

  const definitions = graph.nodes.filter(node => nodeIds.has(node.id) && isDefinitionNode(node));
  const nodes = graph.nodes.filter((node) => nodeIds.has(node.id) && endpoint(node.id) === node.id);
  const contextNodeIds = new Set(
    nodes
      .filter(
        (node) =>
          !activeAreas.has(node.area_id) ||
          node.kind === "context" ||
          node.kind === "unresolved",
      )
      .map((node) => node.id),
  );
  const unresolvedNodeIds = new Set(
    nodes
      .filter((node) => node.kind === "unresolved")
      .map((node) => node.id),
  );
  const contextEdgeIds = new Set(
    edges
      .filter(
        (edge) =>
          contextNodeIds.has(edge.source_id) ||
          contextNodeIds.has(edge.target_id),
      )
      .map((edge) => edge.id),
  );
  const nodeRegions = new Map();
  for (const node of nodes) {
    if (!contextNodeIds.has(node.id)) {
      nodeRegions.set(node.id, node.area_id);
    } else if (isDefinitionNode(node) && node.area_id) {
      nodeRegions.set(node.id, areaContextRegionId(node.area_id));
    } else {
      nodeRegions.set(node.id, EXTERNAL_CONTEXT_REGION_ID);
    }
  }

  const activeRegionList = graph.areas
    .filter((area) => activeAreas.has(area.id))
    .map((area) => ({
      id: area.id,
      area_id: area.id,
      label: area.label,
      context: false,
      external: false,
      node_count: definitions.filter(node => node.area_id === area.id).length,
    }));

  for (const area of graph.areas) {
    if (activeAreas.has(area.id)) continue;
    const regionId = areaContextRegionId(area.id);
    const nodeCount = definitions.filter(node => node.area_id === area.id).length;
    if (!nodeCount) continue;
    activeRegionList.push({
      id: regionId,
      area_id: area.id,
      label: `${area.label} · one-hop context`,
      context: true,
      external: false,
      node_count: nodeCount,
    });
  }

  const externalNodeCount = nodes.filter(
    (node) => nodeRegions.get(node.id) === EXTERNAL_CONTEXT_REGION_ID,
  ).length;
  if (externalNodeCount) {
    activeRegionList.push({
      id: EXTERNAL_CONTEXT_REGION_ID,
      area_id: "",
      label: "External and unresolved endpoints",
      context: true,
      external: true,
      node_count: externalNodeCount,
    });
  }

  return {
    nodes,
    activeDefinitionCount: definitions.filter(node => activeAreas.has(node.area_id)).length,
    edges,
    activeRegions: activeRegionList,
    nodeRegions,
    contextNodeIds,
    unresolvedNodeIds,
    contextEdgeIds,
    aspectOwners: owners,
    internalCounts,
    collapsedFacets: collapsed,
  };
}

export function focusSets(model, selected) {
  const selectedNode = selected?.type === "node" && model.nodes.find(node => node.id === selected.id);
  if (selectedNode?.kind === "semantic-area") {
    selected = { type: "area", id: selectedNode.id };
  }
  const nodes = new Set();
  const edges = new Set();
  const regions = new Set();
  if (
    selected?.type === "node" &&
    model.nodes.some((node) => node.id === selected.id)
  ) {
    nodes.add(selected.id);
    for (const node of model.nodes) {
      if (model.aspectOwners?.get(node.id) === selected.id) nodes.add(node.id);
    }
    for (const edge of model.edges) {
      if (nodes.has(edge.source_id) || nodes.has(edge.target_id)) {
        edges.add(edge.id);
      }
    }
    for (const edge of model.edges.filter(edge => edges.has(edge.id))) {
      nodes.add(edge.source_id);
      nodes.add(edge.target_id);
    }
  } else if (
    selected?.type === "edge" &&
    model.edges.some((edge) => edge.id === selected.id)
  ) {
    const edge = model.edges.find((candidate) => candidate.id === selected.id);
    edges.add(edge.id);
    nodes.add(edge.source_id);
    nodes.add(edge.target_id);
  } else if (
    selected?.type === "area" && selected.id &&
    model.activeRegions.some((region) => region.id === selected.id || region.area_id === selected.id)
  ) {
    const region = model.activeRegions.find(region => region.id === selected.id || region.area_id === selected.id);
    regions.add(region.id);
    for (const node of model.nodes) {
      if (model.nodeRegions.get(node.id) === region.id) nodes.add(node.id);
    }
    for (const edge of model.edges) {
      if (edge.area_id === region.area_id || model.nodeRegions.get(edge.source_id) === region.id
        || model.nodeRegions.get(edge.target_id) === region.id) {
        edges.add(edge.id);
        nodes.add(edge.source_id);
        nodes.add(edge.target_id);
      }
    }
  }
  // Containers explain ownership without adding their own relationships to an Aspect's focus.
  for (const id of [...nodes]) {
    const owner = model.aspectOwners?.get(id);
    if (owner) nodes.add(owner);
  }
  return {
    nodes,
    edges,
    regions,
    hasFocus: Boolean(nodes.size || edges.size || regions.size),
  };
}

export function selectedEdge(graph, model, selected) {
  if (selected?.type !== "edge") return null;
  return model?.edges.find(edge => edge.id === selected.id)
    || graph.edges.find(edge => edge.id === selected.id) || null;
}

export function retainedSelection(graph, model, selected) {
  return selected?.type === "edge" && !selectedEdge(graph, model, selected) ? null : selected;
}

export function selectedAreaId(graph, selected, model = graph) {
  if (!selected) return "";
  if (selected.type === "area") return selected.id;
  if (selected.type === "node") {
    const node = graph.nodes.find(
      (candidate) => candidate.id === selected.id,
    );
    return effectiveNodeAreaId(node);
  }
  if (selected.type === "edge") {
    return selectedEdge(graph, model, selected)?.area_id || "";
  }
  return "";
}

export function isSelectionVisible(model, selection) {
  if (!selection) return false;
  if (selection.type === "area") {
    return Boolean(selection.id) && model.activeRegions.some((region) => region.id === selection.id || region.area_id === selection.id);
  }
  if (selection.type === "node") {
    return model.nodes.some((node) => node.id === selection.id);
  }
  if (selection.type === "edge") {
    return model.edges.some((edge) => edge.id === selection.id);
  }
  return false;
}

export { areaPalette } from "./palette.js";
