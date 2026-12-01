export function diagramElementLabel(kind, type, nodeKind) {
  if (type === "group") return "Region";
  if (kind === "stateDiagram-v2") {
    if (type === "edge") return "Transition";
    if (nodeKind === "initial") return "Initial state";
    if (nodeKind === "final") return "Final state";
    return "State";
  }
  if (diagramIsMindmap(kind)) {
    if (type === "edge") return "Branch";
    return nodeKind === "root" ? "Root topic" : "Topic";
  }
  return type === "edge" ? "Edge" : "Node";
}

export function diagramIsMindmap(kind) {
  return kind === "mindmap";
}
