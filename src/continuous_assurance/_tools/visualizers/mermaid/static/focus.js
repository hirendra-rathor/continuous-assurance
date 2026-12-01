export function focusForSelection(graph, selection) {
  const empty = focusResult();
  if (!selection || !graph) return empty;
  if (graph.focus_policy === "hierarchy") {
    if (selection.type === "node") {
      return hierarchyFocus(graph, selection.id);
    }
    if (selection.type === "edge") return edgeFocus(graph, selection.id);
    return empty;
  }
  if (selection.type === "group") return regionFocus(graph, selection.id);
  if (selection.type === "edge") return edgeFocus(graph, selection.id);
  if (selection.type !== "node") return empty;

  if (!hasDirectedIncidence(graph.edges, selection.id)) return oneHopFocus(graph, selection.id);
  return flowFocus(graph, selection.id);
}

export function selectionDetails(graph, selection) {
  if (!graph || !selection) return null;
  const collection = selection.type === "node"
    ? graph.nodes
    : selection.type === "edge"
      ? graph.edges
      : graph.groups;
  return collection.find(candidate => candidate.id === selection.id);
}

function hierarchyFocus(graph, nodeId) {
  const incoming = hierarchyAncestors(graph, nodeId);
  const outgoing = hierarchyDescendants(graph, nodeId);
  return {
    ...focusResult(),
    nodes: new Set([...incoming.nodes, ...outgoing.nodes]),
    edges: new Set([...incoming.edges, ...outgoing.edges]),
    incomingNodes: incoming.nodes,
    incomingEdges: incoming.edges,
    outgoingNodes: outgoing.nodes,
    outgoingEdges: outgoing.edges,
    hasFocus: true,
  };
}

function hierarchyAncestors(graph, nodeId) {
  const parentEdge = new Map(
    graph.edges.map((edge) => [edge.target, edge]),
  );
  const nodes = new Set([nodeId]);
  const edges = new Set();
  let current = nodeId;
  while (
    parentEdge.has(current)
    && !nodes.has(parentEdge.get(current).source)
  ) {
    const edge = parentEdge.get(current);
    edges.add(edge.id);
    nodes.add(edge.source);
    current = edge.source;
  }
  return { nodes, edges };
}

function hierarchyDescendants(graph, nodeId) {
  return walk([nodeId], adjacency(directedArcs(graph.edges)));
}

function flowFocus(graph, nodeId) {
  const arcs = directedArcs(graph.edges);
  const cycleNodes = selectedComponent(graph.nodes, arcs, nodeId);
  const cycleSet = new Set(cycleNodes);
  const reverse = adjacency(arcs.map((arc) => ({
    from: arc.to,
    to: arc.from,
    edge: arc.edge,
  })));
  const forward = adjacency(arcs);
  const incoming = walk(cycleNodes, reverse);
  const outgoing = walk(cycleNodes, forward);
  const nodes = new Set([...cycleNodes, ...incoming.nodes, ...outgoing.nodes]);
  const edges = new Set([...incoming.edges, ...outgoing.edges]);
  const cycleEdges = new Set(
    arcs
      .filter((arc) => cycleSet.has(arc.from) && cycleSet.has(arc.to))
      .map((arc) => arc.edge),
  );
  addAll(edges, cycleEdges);
  addAll(nodes, undirectedNeighbors(graph.edges, nodeId));
  const attachments = undirectedEdgesWithinNodes(graph.edges, nodes);
  addAll(edges, attachments.edges);
  return {
    ...focusResult(),
    nodes,
    edges,
    incomingNodes: incoming.nodes,
    incomingEdges: incoming.edges,
    outgoingNodes: outgoing.nodes,
    outgoingEdges: outgoing.edges,
    cycleNodes: cycleSet.size > 1 || cycleEdges.size > 0 ? cycleSet : new Set(),
    cycleEdges,
    attachmentNodes: attachments.nodes,
    attachmentEdges: attachments.edges,
    hasFocus: nodes.size > 0,
  };
}

function oneHopFocus(graph, nodeId) {
  const nodes = new Set([nodeId]);
  const edges = new Set();
  for (const edge of graph.edges) {
    if (edge.source !== nodeId && edge.target !== nodeId) continue;
    edges.add(edge.id);
    nodes.add(edge.source);
    nodes.add(edge.target);
  }
  const attachments = undirectedEdgesWithinNodes(
    graph.edges.filter((edge) => edges.has(edge.id)),
    nodes,
  );
  return {
    ...focusResult(),
    nodes,
    edges,
    attachmentNodes: attachments.nodes,
    attachmentEdges: attachments.edges,
    hasFocus: true,
  };
}

function edgeFocus(graph, edgeId) {
  const edge = graph.edges.find((candidate) => candidate.id === edgeId);
  if (!edge) return focusResult();
  const nodes = new Set([edge.source, edge.target]);
  const attachments = undirectedEdgesWithinNodes([edge], nodes);
  return {
    ...focusResult(),
    nodes,
    edges: new Set([edge.id]),
    attachmentNodes: attachments.nodes,
    attachmentEdges: attachments.edges,
    hasFocus: true,
  };
}

function regionFocus(graph, groupId) {
  const group = graph.groups.find((candidate) => candidate.id === groupId);
  if (!group) return focusResult();
  const nodes = new Set(group.node_ids);
  const edges = new Set(
    graph.edges
      .filter((edge) => nodes.has(edge.source) && nodes.has(edge.target))
      .map((edge) => edge.id),
  );
  const attachments = undirectedEdgesWithinNodes(graph.edges, nodes);
  return {
    ...focusResult(),
    nodes,
    edges,
    groups: new Set([group.id]),
    attachmentNodes: attachments.nodes,
    attachmentEdges: attachments.edges,
    hasFocus: true,
  };
}

function hasDirectedIncidence(edges, nodeId) {
  return edges.some((edge) => (
    edge.direction !== "undirected"
    && (edge.source === nodeId || edge.target === nodeId)
  ));
}

function directedArcs(edges) {
  const arcs = [];
  for (const edge of edges) {
    if (edge.direction === "undirected") continue;
    if (edge.direction !== "reverse") {
      arcs.push({ from: edge.source, to: edge.target, edge: edge.id });
    }
    if (["reverse", "both"].includes(edge.direction)) {
      arcs.push({ from: edge.target, to: edge.source, edge: edge.id });
    }
  }
  return arcs;
}

function undirectedNeighbors(edges, selectedId) {
  const nodes = new Set();
  for (const edge of edges) {
    if (edge.direction !== "undirected") continue;
    if (edge.source !== selectedId && edge.target !== selectedId) continue;
    nodes.add(edge.source === selectedId ? edge.target : edge.source);
  }
  return nodes;
}

function undirectedEdgesWithinNodes(edges, focusedNodes) {
  const nodes = new Set();
  const attachments = new Set();
  for (const edge of edges) {
    if (edge.direction !== "undirected") continue;
    if (!focusedNodes.has(edge.source) || !focusedNodes.has(edge.target)) continue;
    attachments.add(edge.id);
    nodes.add(edge.source);
    nodes.add(edge.target);
  }
  return { nodes, edges: attachments };
}

function adjacency(arcs) {
  const result = new Map();
  for (const arc of arcs) {
    if (!result.has(arc.from)) result.set(arc.from, []);
    result.get(arc.from).push(arc);
  }
  return result;
}

function walk(starts, graph) {
  const nodes = new Set(starts);
  const edges = new Set();
  const queue = [...starts];
  while (queue.length) {
    const current = queue.shift();
    for (const arc of graph.get(current) || []) {
      edges.add(arc.edge);
      if (nodes.has(arc.to)) continue;
      nodes.add(arc.to);
      queue.push(arc.to);
    }
  }
  return { nodes, edges };
}

function selectedComponent(nodes, arcs, selectedId) {
  const graph = adjacency(arcs);
  const indexById = new Map();
  const lowById = new Map();
  const stack = [];
  const onStack = new Set();
  const components = [];
  let nextIndex = 0;

  function visit(nodeId) {
    indexById.set(nodeId, nextIndex);
    lowById.set(nodeId, nextIndex);
    nextIndex += 1;
    stack.push(nodeId);
    onStack.add(nodeId);
    for (const arc of graph.get(nodeId) || []) {
      if (!indexById.has(arc.to)) {
        visit(arc.to);
        lowById.set(nodeId, Math.min(lowById.get(nodeId), lowById.get(arc.to)));
      } else if (onStack.has(arc.to)) {
        lowById.set(nodeId, Math.min(lowById.get(nodeId), indexById.get(arc.to)));
      }
    }
    if (lowById.get(nodeId) !== indexById.get(nodeId)) return;
    const component = [];
    while (stack.length) {
      const member = stack.pop();
      onStack.delete(member);
      component.push(member);
      if (member === nodeId) break;
    }
    components.push(component);
  }

  for (const node of nodes) {
    if (!indexById.has(node.id)) visit(node.id);
  }
  return components.find((component) => component.includes(selectedId)) || [selectedId];
}

function focusResult() {
  return {
    nodes: new Set(),
    edges: new Set(),
    groups: new Set(),
    incomingNodes: new Set(),
    incomingEdges: new Set(),
    outgoingNodes: new Set(),
    outgoingEdges: new Set(),
    cycleNodes: new Set(),
    cycleEdges: new Set(),
    attachmentNodes: new Set(),
    attachmentEdges: new Set(),
    hasFocus: false,
  };
}

function addAll(target, values) {
  for (const value of values) target.add(value);
}
