import { createGraphInteractions } from "/graph-core/interactions.js";
import {
  applyViewBox,
  graphPointFromEvent,
  panViewBox,
  zoomViewBox,
} from "/graph-core/viewport.js";
import { diagramElementLabel, diagramIsMindmap } from "./diagram.js";
import { focusForSelection } from "./focus.js";
import { graphSvg, state } from "./state.js";

const focusClasses = [
  "diagram-selected",
  "diagram-focused",
  "diagram-incoming",
  "diagram-outgoing",
  "diagram-attachment",
  "diagram-cycle",
  "diagram-muted",
];
const markerScale = 1.3;

export function createDiagramSurface(callbacks) {
  const interactions = createGraphInteractions({
    svg: graphSvg,
    state,
    getBounds: () => state.bounds,
    canStartNodeDrag: (event) => (
      event.button === 0
      && Boolean(state.diagram?.interactive)
      && !diagramIsMindmap(state.diagram?.kind)
    ),
    canStartPan: (event) => event.button === 0,
    deferMovementUntilDrag: true,
    dragThreshold: 3,
    preventDefaultOnDrag: true,
    onSelect: callbacks.onSelect,
    onNodeDragMoveStart: (nodeId, drag) => {
      callbacks.onSelect({ type: "node", id: nodeId });
      drag.element?.classList.add("diagram-selected");
    },
    onNodeMove: updateDraggedNode,
    onNodeDragEnd: (_nodeId, result) => {
      if (!result.moved) return;
      state.layoutChanged = true;
      callbacks.onLayoutChange?.();
    },
    viewport: {
      applyViewBox: applyCurrentViewBox,
      graphPointFromEvent: (event) => graphPointFromEvent(
        graphSvg,
        state.viewBox,
        event,
      ),
      panViewBox: (drag, event) => panViewBox(graphSvg, drag, event),
      zoomViewBox: (event) => zoomViewBox(
        state.viewBox,
        event,
        graphSvg,
        state.bounds,
        {
          sensitivity: 0.0014,
          minimumWidth: 120,
          minimumMaximumWidth: 4000,
          maximumScale: 80,
        },
      ),
    },
  });
  interactions.install();

  function mount(diagram) {
    const parsed = new DOMParser().parseFromString(diagram.svg, "image/svg+xml");
    if (parsed.querySelector("parsererror") || parsed.documentElement.localName !== "svg") {
      throw new Error("Rendered Mermaid SVG could not be loaded by the browser");
    }
    const renderedRoot = parsed.documentElement;
    if (!diagram.root_id || renderedRoot.id !== diagram.root_id) {
      throw new Error("Rendered Mermaid SVG root identity does not match its adapter payload");
    }
    const children = [...renderedRoot.childNodes].map((child) => (
      document.importNode(child, true)
    ));
    graphSvg.replaceChildren(...children);
    graphSvg.id = diagram.root_id;
    graphSvg.setAttribute(
      "class",
      `diagram-svg ${renderedRoot.getAttribute("class") || ""}`.trim(),
    );
    graphSvg.setAttribute(
      "aria-roledescription",
      renderedRoot.getAttribute("aria-roledescription") || diagram.kind,
    );

    state.diagram = diagram;
    state.bounds = { ...diagram.view_box };
    state.positions = new Map(
      diagram.graph.nodes.map((node) => [node.id, { ...node.point }]),
    );
    state.originalPositions = new Map(
      diagram.graph.nodes.map((node) => [node.id, { ...node.point }]),
    );
    state.manualPositions = new Map();
    state.nodeSizes = new Map();
    state.annotationPositions = new Map(
      (diagram.graph.annotations || []).map((annotation) => (
        [annotation.id, { ...annotation.point }]
      )),
    );
    state.originalAnnotationPositions = new Map(
      (diagram.graph.annotations || []).map((annotation) => (
        [annotation.id, { ...annotation.point }]
      )),
    );
    state.annotationSizes = new Map();
    state.originalEdgePaths = new Map();
    state.originalEdgeLabels = new Map();
    primeElementCaches();
    state.layoutChanged = false;

    decorateMarkers();
    decorateNodes(interactions);
    decorateEdges();
    decorateAnnotations();
    decorateGroups();
    state.viewBox = fitBounds(state.bounds, 0.02);
    state.isFit = true;
    applyCurrentViewBox();
    applySelection();
    callbacks.onLayoutChange?.();
  }

  function restoreLayout() {
    if (!state.diagram) return;
    for (const node of state.diagram.graph.nodes) {
      const point = state.originalPositions.get(node.id);
      const element = elementByDomId(node.dom_id);
      if (!point || !element) continue;
      state.positions.set(node.id, { ...point });
      element.setAttribute("transform", `translate(${round(point.x)}, ${round(point.y)})`);
    }
    for (const edge of state.diagram.graph.edges) {
      const paths = pathElementsForEdge(edge);
      for (const path of paths) {
        const originalPath = state.originalEdgePaths.get(path.id);
        if (originalPath === undefined) continue;
        path.setAttribute("d", originalPath);
        edgeHitForPath(edge.id, path.id)?.setAttribute("d", originalPath);
      }
      if (paths[0]) positionSourceDot(edge, paths[0]);
      const label = edgeLabelElement(edge);
      const originalLabel = state.originalEdgeLabels.get(edge.id);
      if (label && originalLabel !== undefined) {
        label.setAttribute("transform", originalLabel);
      }
    }
    for (const annotation of state.diagram.graph.annotations || []) {
      const point = state.originalAnnotationPositions.get(annotation.id);
      const element = elementByDomId(annotation.dom_id);
      if (point && element) {
        state.annotationPositions.set(annotation.id, { ...point });
        element.setAttribute("transform", `translate(${round(point.x)}, ${round(point.y)})`);
      }
      const connector = elementByDomId(annotation.edge_dom_id);
      const originalPath = state.originalEdgePaths.get(annotation.edge_dom_id);
      if (connector && originalPath !== undefined) {
        connector.setAttribute("d", originalPath);
      }
    }
    state.manualPositions.clear();
    state.layoutChanged = false;
    callbacks.onLayoutChange?.();
  }

  function applySelection() {
    const graph = state.diagram?.graph;
    const focus = focusForSelection(graph, state.selected);
    state.currentFocus = focus;
    clearFocusClasses();
    if (!focus.hasFocus) return focus;

    for (const node of graph.nodes) {
      const element = elementByDomId(node.dom_id);
      if (!element) continue;
      const selected = state.selected?.type === "node" && state.selected.id === node.id;
      element.classList.toggle("diagram-selected", selected);
      element.classList.toggle("diagram-focused", focus.nodes.has(node.id));
      element.classList.toggle("diagram-incoming", focus.incomingNodes.has(node.id));
      element.classList.toggle("diagram-outgoing", focus.outgoingNodes.has(node.id));
      element.classList.toggle("diagram-attachment", focus.attachmentNodes.has(node.id));
      element.classList.toggle("diagram-cycle", focus.cycleNodes.has(node.id));
      element.classList.toggle(
        "diagram-muted",
        !focus.nodes.has(node.id) && !selected,
      );
    }
    for (const edge of graph.edges) {
      const paths = pathElementsForEdge(edge);
      const label = edgeLabelElement(edge);
      const sourceDot = sourceDotElement(edge.id);
      const selected = state.selected?.type === "edge" && state.selected.id === edge.id;
      for (const element of [...paths, label, sourceDot].filter(Boolean)) {
        element.classList.toggle("diagram-selected", selected);
        element.classList.toggle("diagram-focused", focus.edges.has(edge.id));
        element.classList.toggle("diagram-incoming", focus.incomingEdges.has(edge.id));
        element.classList.toggle("diagram-outgoing", focus.outgoingEdges.has(edge.id));
        element.classList.toggle("diagram-attachment", focus.attachmentEdges.has(edge.id));
        element.classList.toggle("diagram-cycle", focus.cycleEdges.has(edge.id));
        element.classList.toggle(
          "diagram-muted",
          !focus.edges.has(edge.id) && !selected,
        );
      }
      for (const hit of edgeHitElements(edge.id)) {
        hit.classList.toggle("diagram-muted", !focus.edges.has(edge.id) && !selected);
      }
    }
    for (const annotation of graph.annotations || []) {
      const focused = focus.nodes.has(annotation.owner_id);
      for (const element of [
        elementByDomId(annotation.dom_id),
        elementByDomId(annotation.edge_dom_id),
      ].filter(Boolean)) {
        element.classList.toggle("diagram-focused", focused);
        element.classList.toggle("diagram-muted", !focused);
      }
    }
    for (const group of graph.groups) {
      const element = elementByDomId(group.dom_id);
      if (!element) continue;
      const selected = state.selected?.type === "group" && state.selected.id === group.id;
      const containsFocus = group.node_ids.some((id) => focus.nodes.has(id));
      element.classList.toggle("diagram-selected", selected);
      element.classList.toggle("diagram-focused", containsFocus || focus.groups.has(group.id));
      element.classList.toggle("diagram-muted", !containsFocus && !selected);
    }
    return focus;
  }

  function fit() {
    state.viewBox = fitBounds(state.bounds, 0.02);
    state.isFit = true;
    applyCurrentViewBox();
  }

  function fitFocus() {
    const focus = state.currentFocus;
    if (!focus?.hasFocus) return fit();
    const bounds = boundsForNodes(focus.nodes);
    if (!bounds) return fit();
    state.viewBox = fitBounds(bounds, 0.18);
    state.isFit = false;
    applyCurrentViewBox();
  }

  return {
    mount,
    restoreLayout,
    applySelection,
    fit,
    fitFocus,
    applyViewBox: applyCurrentViewBox,
  };
}

function decorateNodes(interactions) {
  for (const node of state.diagram.graph.nodes) {
    const element = elementByDomId(node.dom_id);
    if (!element) throw new Error(`Rendered node is unavailable: ${node.id}`);
    const shape = [...element.children].find((child) => (
      ["rect", "circle", "ellipse", "polygon", "path"].includes(child.localName)
    ));
    if (
      shape
      && !shape.getAttribute("style")?.trim()
      && !["initial", "final"].includes(node.kind)
      && !diagramIsMindmap(state.diagram?.kind)
    ) {
      element.classList.add("diagram-node-default");
    }
    element.dataset.nodeId = node.id;
    element.tabIndex = 0;
    element.setAttribute("role", "button");
    const nodeType = diagramElementLabel(state.diagram.kind, "node", node.kind);
    const nodeIdentity = diagramIsMindmap(state.diagram.kind)
      ? `at depth ${node.depth}`
      : node.id;
    element.setAttribute(
      "aria-label",
      `${node.label}; Mermaid ${nodeType.toLowerCase()} ${nodeIdentity}`,
    );
    const bounds = element.getBBox();
    state.nodeSizes.set(node.id, {
      width: Math.max(20, bounds.width),
      height: Math.max(20, bounds.height),
    });
    const select = () => {
      if (state.suppressNextClick) {
        state.suppressNextClick = false;
        return;
      }
      state.selected = { type: "node", id: node.id };
      graphSvg.dispatchEvent(new CustomEvent("selection-change"));
    };
    element.addEventListener("click", (event) => {
      event.stopPropagation();
      select();
    });
    element.addEventListener("keydown", (event) => {
      if (event.key === "Enter" || event.key === " ") {
        event.preventDefault();
        select();
      }
    });
    element.addEventListener("pointerdown", (event) => {
      const started = interactions.beginNodeDrag(event, {
        id: node.id,
        point: state.positions.get(node.id),
        element,
        captureTarget: element,
        incidentEdges: state.diagram.graph.edges.filter(
          (edge) => edge.source === node.id || edge.target === node.id,
        ),
      });
      if (started && state.dragging) {
        state.dragging.annotationOrigins = new Map(
          (state.diagram.graph.annotations || [])
            .filter((annotation) => annotation.owner_id === node.id)
            .map((annotation) => [
              annotation.id,
              { ...state.annotationPositions.get(annotation.id) },
            ]),
        );
      }
    });
  }
}

function decorateEdges() {
  for (const edge of state.diagram.graph.edges) {
    const select = (event) => {
      event.stopPropagation();
      state.selected = { type: "edge", id: edge.id };
      graphSvg.dispatchEvent(new CustomEvent("selection-change"));
    };
    const hits = [];
    const paths = pathElementsForEdge(edge);
    const expectedPathCount = (edge.dom_ids || [edge.dom_id]).length;
    if (paths.length !== expectedPathCount) {
      throw new Error(`Rendered edge is unavailable: ${edge.id}`);
    }
    const keyboardPath = edge.source === edge.target
      ? paths.find((path) => path.hasAttribute("marker-end")) || paths.at(-1)
      : paths[0];
    for (const path of paths) {
      state.originalEdgePaths.set(path.id, path.getAttribute("d") || "");
      path.dataset.edgeId = edge.id;
      const hit = path.cloneNode(false);
      hit.removeAttribute("id");
      hit.removeAttribute("marker-start");
      hit.removeAttribute("marker-end");
      hit.removeAttribute("style");
      hit.setAttribute("class", "diagram-edge-hit");
      hit.dataset.edgeHitId = edge.id;
      hit.dataset.edgePathId = path.id;
      if (path === keyboardPath) {
        const edgeType = diagramElementLabel(state.diagram.kind, "edge");
        const edgeName = edge.label || edgeType;
        const source = state.diagram.graph.nodes.find(
          (node) => node.id === edge.source,
        );
        const target = state.diagram.graph.nodes.find(
          (node) => node.id === edge.target,
        );
        const sourceName = diagramIsMindmap(state.diagram.kind)
          ? source?.label || edge.source
          : edge.source;
        const targetName = diagramIsMindmap(state.diagram.kind)
          ? target?.label || edge.target
          : edge.target;
        hit.tabIndex = 0;
        hit.setAttribute("role", "button");
        hit.setAttribute(
          "aria-label",
          `${edgeName}; Mermaid ${edgeType.toLowerCase()} ${sourceName} to ${targetName}`,
        );
      } else {
        hit.tabIndex = -1;
        hit.setAttribute("aria-hidden", "true");
      }
      hit.addEventListener("click", select);
      hit.addEventListener("keydown", (event) => {
        if (event.key === "Enter" || event.key === " ") {
          event.preventDefault();
          select(event);
        }
      });
      path.after(hit);
      hits.push(hit);
    }
    state.edgeHitElements.set(edge.id, hits);
    createSourceDot(edge, paths[0]);

    const label = edgeLabelElement(edge);
    if (label) {
      state.originalEdgeLabels.set(edge.id, label.getAttribute("transform") || "");
      label.dataset.edgeLabelId = edge.id;
      label.tabIndex = edge.label ? 0 : -1;
      if (edge.label) {
        label.setAttribute("role", "button");
        label.addEventListener("click", select);
        label.addEventListener("keydown", (event) => {
          if (event.key === "Enter" || event.key === " ") {
            event.preventDefault();
            select(event);
          }
        });
      }
    }
  }
}

function decorateAnnotations() {
  for (const annotation of state.diagram.graph.annotations || []) {
    const element = elementByDomId(annotation.dom_id);
    const connector = elementByDomId(annotation.edge_dom_id);
    if (!element || !connector) {
      throw new Error(`Rendered state note is unavailable: ${annotation.id}`);
    }
    const bounds = element.getBBox();
    state.annotationSizes.set(annotation.id, {
      width: Math.max(20, bounds.width),
      height: Math.max(20, bounds.height),
    });
    state.originalEdgePaths.set(
      annotation.edge_dom_id,
      connector.getAttribute("d") || "",
    );
  }
}

function decorateGroups() {
  for (const group of state.diagram.graph.groups) {
    const element = elementByDomId(group.dom_id);
    if (!element) throw new Error(`Rendered region is unavailable: ${group.id}`);
    const frame = [...element.children].find((child) => child.localName === "rect");
    if (frame && !frame.getAttribute("style")?.trim()) {
      element.classList.add("diagram-region-default");
    }
    const title = element.querySelector(".cluster-label text, .cluster-label span");
    if (title && !title.getAttribute("style")?.trim()) {
      element.classList.add("diagram-region-title-default");
      enlargeRegionTitle(element);
    }
    element.dataset.groupId = group.id;
    element.tabIndex = 0;
    element.setAttribute("role", "button");
    element.setAttribute("aria-label", `${group.label}; Mermaid subgraph`);
    const select = (event) => {
      event.stopPropagation();
      state.selected = { type: "group", id: group.id };
      graphSvg.dispatchEvent(new CustomEvent("selection-change"));
    };
    element.addEventListener("click", select);
    element.addEventListener("keydown", (event) => {
      if (event.key === "Enter" || event.key === " ") {
        event.preventDefault();
        select(event);
      }
    });
  }
}

function decorateMarkers() {
  for (const marker of graphSvg.querySelectorAll("marker")) {
    const flowchartMarker = marker.id.includes("point");
    const stateMarker = marker.id.includes("stateDiagram-barbEnd");
    if (!flowchartMarker && !stateMarker) continue;
    if (flowchartMarker) {
      for (const attribute of ["markerWidth", "markerHeight"]) {
        const value = Number(marker.getAttribute(attribute));
        if (Number.isFinite(value)) {
          marker.setAttribute(attribute, String(round(value * markerScale)));
        }
      }
    }
    for (const shape of marker.querySelectorAll("path, polygon")) {
      shape.style.setProperty("fill", "context-stroke", "important");
      shape.style.setProperty("stroke", "context-stroke", "important");
    }
  }
}

function createSourceDot(edge, path) {
  if (
    edge.show_source_dot === false
    || !["forward", "reverse"].includes(edge.direction)
  ) return;
  const root = graphSvg.querySelector(".root") || graphSvg;
  let layer = root.querySelector(":scope > .diagram-source-dots");
  if (!layer) {
    layer = document.createElementNS("http://www.w3.org/2000/svg", "g");
    layer.setAttribute("class", "diagram-source-dots");
    root.append(layer);
  }
  const dot = document.createElementNS("http://www.w3.org/2000/svg", "circle");
  dot.setAttribute("class", "diagram-source-dot");
  dot.dataset.sourceDotId = edge.id;
  dot.setAttribute("r", "6");
  dot.setAttribute("aria-hidden", "true");
  layer.append(dot);
  state.sourceDotElements.set(edge.id, dot);
  positionSourceDot(edge, path, dot);
}

function primeElementCaches() {
  state.elementsByDomId = new Map(
    [...graphSvg.querySelectorAll("[id]")].map((element) => [element.id, element]),
  );
  state.edgeLabelElements = new Map(
    [...graphSvg.querySelectorAll(".edgeLabels .label[data-id]")]
      .map((element) => [element.getAttribute("data-id"), element.parentElement]),
  );
  state.edgeHitElements = new Map();
  state.sourceDotElements = new Map();
}

function positionSourceDot(edge, path, dot = sourceDotElement(edge.id)) {
  if (!dot) return;
  const length = path.getTotalLength();
  const point = path.getPointAtLength(edge.direction === "reverse" ? length : 0);
  dot.setAttribute("cx", String(round(point.x)));
  dot.setAttribute("cy", String(round(point.y)));
}

function enlargeRegionTitle(element) {
  const foreignObject = element.querySelector(".cluster-label foreignObject");
  if (!foreignObject) return;
  const width = Number(foreignObject.getAttribute("width"));
  const height = Number(foreignObject.getAttribute("height"));
  if (Number.isFinite(width)) {
    const expandedWidth = width * 1.16;
    foreignObject.setAttribute("x", String(round((width - expandedWidth) / 2)));
    foreignObject.setAttribute("width", String(round(expandedWidth)));
  }
  if (Number.isFinite(height)) {
    foreignObject.setAttribute("height", String(Math.max(30, round(height * 1.2))));
  }
  foreignObject.style.overflow = "visible";
}

function updateDraggedNode(nodeId, proposed, incidentEdges, drag) {
  const point = constrainedPoint(nodeId, proposed);
  state.positions.set(nodeId, point);
  state.manualPositions.set(nodeId, point);
  drag.element.setAttribute("transform", `translate(${round(point.x)}, ${round(point.y)})`);
  updateAttachedAnnotations(nodeId, point, drag);
  for (const edge of incidentEdges) updateEdge(edge);
}

function updateAttachedAnnotations(nodeId, point, drag) {
  const delta = {
    x: point.x - drag.origin.x,
    y: point.y - drag.origin.y,
  };
  for (const annotation of state.diagram.graph.annotations || []) {
    if (annotation.owner_id !== nodeId) continue;
    const origin = drag.annotationOrigins?.get(annotation.id);
    const element = elementByDomId(annotation.dom_id);
    const connector = elementByDomId(annotation.edge_dom_id);
    if (!origin || !element || !connector) continue;
    const annotationPoint = {
      x: origin.x + delta.x,
      y: origin.y + delta.y,
    };
    state.annotationPositions.set(annotation.id, annotationPoint);
    element.setAttribute(
      "transform",
      `translate(${round(annotationPoint.x)}, ${round(annotationPoint.y)})`,
    );
    const route = connectedRoute(
      point,
      annotationPoint,
      state.nodeSizes.get(nodeId),
      state.annotationSizes.get(annotation.id),
    );
    connector.setAttribute("d", route.d);
  }
}

function constrainedPoint(nodeId, proposed) {
  const groups = state.diagram.graph.groups
    .filter((group) => group.node_ids.includes(nodeId))
    .sort((left, right) => (
      left.frame.width * left.frame.height - right.frame.width * right.frame.height
    ));
  const frame = groups[0]?.frame;
  if (!frame) return proposed;
  const size = state.nodeSizes.get(nodeId) || { width: 0, height: 0 };
  const margin = 12;
  return {
    x: clamp(
      proposed.x,
      frame.x + size.width / 2 + margin,
      frame.x + frame.width - size.width / 2 - margin,
    ),
    y: clamp(
      proposed.y,
      frame.y + size.height / 2 + margin,
      frame.y + frame.height - size.height / 2 - margin,
    ),
  };
}

function updateEdge(edge) {
  const source = state.positions.get(edge.source);
  const target = state.positions.get(edge.target);
  if (!source || !target) return;
  const paths = pathElementsForEdge(edge);
  if (!paths.length) return;
  const route = edge.source === edge.target
    ? selfLoopRoute(source, state.nodeSizes.get(edge.source))
    : connectedRoute(
      source,
      target,
      state.nodeSizes.get(edge.source),
      state.nodeSizes.get(edge.target),
    );
  const drawable = edge.source === edge.target
    ? paths.find((path) => path.hasAttribute("marker-end")) || paths.at(-1)
    : paths[0];
  for (const path of paths) {
    const pathData = path === drawable ? route.d : "";
    path.setAttribute("d", pathData);
    edgeHitForPath(edge.id, path.id)?.setAttribute("d", pathData);
  }
  positionSourceDot(edge, drawable);
  const label = edgeLabelElement(edge);
  if (label) {
    label.setAttribute("transform", `translate(${round(route.label.x)}, ${round(route.label.y)})`);
  }
}

function connectedRoute(source, target, sourceSize, targetSize) {
  const start = rectangleAnchor(source, target, sourceSize);
  const end = rectangleAnchor(target, source, targetSize);
  const dx = end.x - start.x;
  const dy = end.y - start.y;
  let c1;
  let c2;
  if (Math.abs(dy) >= Math.abs(dx)) {
    const midY = start.y + dy / 2;
    c1 = { x: start.x, y: midY };
    c2 = { x: end.x, y: midY };
  } else {
    const midX = start.x + dx / 2;
    c1 = { x: midX, y: start.y };
    c2 = { x: midX, y: end.y };
  }
  return {
    d: `M${round(start.x)},${round(start.y)}C${round(c1.x)},${round(c1.y)},${round(c2.x)},${round(c2.y)},${round(end.x)},${round(end.y)}`,
    label: cubicPoint(start, c1, c2, end, 0.5),
  };
}

function selfLoopRoute(center, size = { width: 120, height: 80 }) {
  const halfWidth = size.width / 2;
  const halfHeight = size.height / 2;
  const start = { x: center.x + halfWidth * 0.55, y: center.y - halfHeight };
  const end = { x: center.x - halfWidth * 0.55, y: center.y - halfHeight };
  const lift = Math.max(70, halfHeight + 42);
  return {
    d: `M${round(start.x)},${round(start.y)}C${round(center.x + halfWidth + 55)},${round(center.y - lift)},${round(center.x - halfWidth - 55)},${round(center.y - lift)},${round(end.x)},${round(end.y)}`,
    label: { x: center.x, y: center.y - lift },
  };
}

function rectangleAnchor(origin, other, size = { width: 120, height: 80 }) {
  const dx = other.x - origin.x;
  const dy = other.y - origin.y;
  if (!dx && !dy) return { ...origin };
  const halfWidth = Math.max(10, size.width / 2);
  const halfHeight = Math.max(10, size.height / 2);
  const scale = Math.min(
    dx ? halfWidth / Math.abs(dx) : Number.POSITIVE_INFINITY,
    dy ? halfHeight / Math.abs(dy) : Number.POSITIVE_INFINITY,
  );
  return { x: origin.x + dx * scale, y: origin.y + dy * scale };
}

function cubicPoint(start, c1, c2, end, t) {
  const inverse = 1 - t;
  return {
    x: inverse ** 3 * start.x
      + 3 * inverse ** 2 * t * c1.x
      + 3 * inverse * t ** 2 * c2.x
      + t ** 3 * end.x,
    y: inverse ** 3 * start.y
      + 3 * inverse ** 2 * t * c1.y
      + 3 * inverse * t ** 2 * c2.y
      + t ** 3 * end.y,
  };
}

function boundsForNodes(nodeIds) {
  const boxes = [...nodeIds].map((id) => {
    const point = state.positions.get(id);
    const size = state.nodeSizes.get(id);
    if (!point || !size) return null;
    return {
      x: point.x - size.width / 2,
      y: point.y - size.height / 2,
      width: size.width,
      height: size.height,
    };
  }).filter(Boolean);
  if (!boxes.length) return null;
  const minX = Math.min(...boxes.map((box) => box.x));
  const minY = Math.min(...boxes.map((box) => box.y));
  const maxX = Math.max(...boxes.map((box) => box.x + box.width));
  const maxY = Math.max(...boxes.map((box) => box.y + box.height));
  return { x: minX, y: minY, width: maxX - minX, height: maxY - minY };
}

function fitBounds(bounds, paddingRatio) {
  const padding = Math.max(24, Math.max(bounds.width, bounds.height) * paddingRatio);
  const padded = {
    x: bounds.x - padding,
    y: bounds.y - padding,
    width: bounds.width + padding * 2,
    height: bounds.height + padding * 2,
  };
  const viewport = graphSvg.getBoundingClientRect();
  if (!viewport.width || !viewport.height) return padded;
  const graphAspect = padded.width / padded.height;
  const viewportAspect = viewport.width / viewport.height;
  if (graphAspect > viewportAspect) {
    const height = padded.width / viewportAspect;
    return {
      ...padded,
      y: padded.y - (height - padded.height) / 2,
      height,
    };
  }
  const width = padded.height * viewportAspect;
  return {
    ...padded,
    x: padded.x - (width - padded.width) / 2,
    width,
  };
}

function clearFocusClasses() {
  for (const element of graphSvg.querySelectorAll(focusClasses.map((name) => `.${name}`).join(","))) {
    element.classList.remove(...focusClasses);
  }
}

function applyCurrentViewBox() {
  if (state.viewBox) applyViewBox(graphSvg, state.viewBox);
}

function elementByDomId(id) {
  return state.elementsByDomId.get(id) || null;
}

function pathElementsForEdge(edge) {
  return (edge.dom_ids || [edge.dom_id])
    .map((id) => elementByDomId(id))
    .filter(Boolean);
}

function edgeLabelElement(edge) {
  if (edge.label_dom_id) return elementByDomId(edge.label_dom_id);
  return state.edgeLabelElements.get(edge.render_id) || null;
}

function edgeHitElements(edgeId) {
  return state.edgeHitElements.get(edgeId) || [];
}

function edgeHitForPath(edgeId, pathId) {
  return edgeHitElements(edgeId).find((element) => (
    element.dataset.edgePathId === pathId
  )) || null;
}

function sourceDotElement(edgeId) {
  return state.sourceDotElements.get(edgeId) || null;
}

function round(value) {
  return Math.round(value * 100) / 100;
}

function clamp(value, minimum, maximum) {
  if (minimum > maximum) return (minimum + maximum) / 2;
  return Math.min(maximum, Math.max(minimum, value));
}
