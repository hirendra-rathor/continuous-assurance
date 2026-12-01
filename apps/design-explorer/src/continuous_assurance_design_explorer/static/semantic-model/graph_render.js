import { isDefinitionNode } from "./normalization.js";
import { activate, renderFacetFrame } from "./facet_frame.js";
import { classNames, round, svgEl } from "./dom.js";
import {
  edgeGeometry,
  edgeLabelMetrics,
  graphBounds,
  parallelOffsets,
} from "./graph_geometry.js";
import {
  NODE_SIZE,
  computeLayout,
  regionFrames,
  truncate,
  wrapText,
} from "./layout.js";
import {
  nodeAccessibilityLabel,
  nodeTypeLabel,
  relationshipAriaLabel,
} from "./labels.js";
import { areaPalette, effectiveNodeAreaId, focusSets } from "./model.js";
import { els, state } from "./state.js";
import { applyViewBox, fitBoundsToViewport } from "./viewport.js";

export function renderGraph(
  model,
  {
    fit = false,
    relayout = false,
    onActivateArea = () => {},
    onNodePointerDown = () => {},
    onSelect = () => {},
    onToggleFacet = () => {},
  } = {},
) {
  const signature = [
    ...state.activeAreas,
    "|",
    ...model.nodes.map((node) => node.id),
    "|",
    ...model.edges.map((edge) => edge.id),
    ...state.collapsedFacets,
  ].join("\u0000");
  if (
    relayout ||
    state.layoutKey !== signature ||
    state.positions.size === 0
  ) {
    const layout = computeLayout(model, state.manualPositions);
    state.positions = layout.positions;
    state.regionSlots = layout.regionSlots;
    state.nodeSizes = layout.sizes;
    state.layoutKey = signature;
  }
  state.parallel = parallelOffsets(model.edges);
  state.routes = new Map();
  const frames = regionFrames(
    model,
    state.positions,
    state.regionSlots,
  );
  state.currentFrames = frames;

  els.graphSvg.replaceChildren();
  addMarkers();
  if (!state.activeAreas.size) {
    renderEmptyGraph(onActivateArea);
    const definitionCount =
      state.graph.stats.node_count ??
      state.graph.nodes.filter((node) => isDefinitionNode(node)).length;
    els.graphStats.textContent =
      `0 visible · ${definitionCount} definitions · ${state.graph.edges.length} definition links`;
    els.canvasHelp.hidden = true;
    state.viewBox = { x: 0, y: 0, width: 1000, height: 700 };
    applyViewBox();
    return;
  }

  els.canvasHelp.hidden = false;
  const focus = focusSets(model, state.selected);
  const frameLayer = svgEl("g", { class: "area-frames" });
  const edgeLayer = svgEl("g", { class: "edges" });
  const facetLayer = svgEl("g", { class: "facet-frames" });
  const labelLayer = svgEl("g", { class: "edge-labels" });
  const nodeLayer = svgEl("g", { class: "nodes" });
  const controlLayer = svgEl("g", { class: "facet-control-layer" });
  els.graphSvg.append(frameLayer, facetLayer, edgeLayer, labelLayer, nodeLayer, controlLayer);

  for (const frame of frames) {
    frameLayer.append(renderFrame(frame, focus, onSelect));
  }
  for (const edge of model.edges) {
    const geometry = edgeGeometry(
      edge,
      state.positions,
      state.parallel.get(edge.id),
      state.nodeSizes,
    );
    if (!geometry) continue;
    state.routes.set(edge.id, geometry);
    const focused = focus.edges.has(edge.id);
    const selected =
      state.selected?.type === "edge" && state.selected.id === edge.id;
    const muted = focus.hasFocus && !focused && !selected;
    const styles = { focused, selected, muted };
    if (!geometry.internal) edgeLayer.append(
      renderEdge(edge, geometry, model, styles, onSelect),
    );
    (geometry.internal ? controlLayer : labelLayer).append(
      renderEdgeLabel(edge, geometry, styles, onSelect),
    );
  }
  for (const node of model.nodes) {
    const point = state.positions.get(node.id);
    if (!point) continue;
    if (node.kind === "semantic-area") continue;
    if (node.kind === "facet-kind") {
      const selected = state.selected?.type === "node" && state.selected.id === node.id;
      const focused = focus.nodes.has(node.id);
      const facet = renderFacetFrame(node, point, state.nodeSizes.get(node.id), {
        palette: paletteForArea(node.area_id),
        selected, focused, muted: focus.hasFocus && !selected && !focused,
        collapsed: state.collapsedFacets.has(node.id),
        onSelect, onToggle: onToggleFacet,
      });
      facetLayer.append(facet.background);
      controlLayer.append(facet.controls);
      continue;
    }
    nodeLayer.append(
      renderNode(node, point, model, focus, {
        onNodePointerDown,
        onSelect,
      }),
    );
  }

  const bounds = graphBounds(
    model.nodes,
    state.positions,
    frames,
    state.routes,
  );
  state.graphBounds = bounds;
  if (fit || !state.viewBox) {
    state.viewBox = fitBoundsToViewport(bounds);
  }
  applyViewBox();

  const contextCount = model.contextNodeIds.size;
  const activeDefinitionCount = model.activeDefinitionCount;
  const diagnostics = state.graph.diagnostics.length;
  const areaLabel = state.activeAreas.size === 1 ? "area" : "areas";
  els.graphStats.textContent =
    `${activeDefinitionCount} active definitions · ${model.edges.length} edges · ` +
    `${state.activeAreas.size} ${areaLabel}` +
    `${contextCount ? ` · ${contextCount} context nodes` : ""}` +
    `${diagnostics ? ` · ${diagnostics} diagnostics` : ""}`;
}

function addMarkers() {
  const defs = svgEl("defs");
  const arrow = svgEl("marker", {
    id: "arrow",
    viewBox: "0 0 10 10",
    refX: "9",
    refY: "5",
    markerWidth: "7",
    markerHeight: "7",
    orient: "auto-start-reverse",
    markerUnits: "strokeWidth",
  });
  arrow.append(
    svgEl("path", {
      d: "M 0 0 L 10 5 L 0 10 z",
      fill: "#667587",
    }),
  );
  const dot = svgEl("marker", {
    id: "origin-dot",
    viewBox: "0 0 10 10",
    refX: "5",
    refY: "5",
    markerWidth: "5",
    markerHeight: "5",
    orient: "auto",
    markerUnits: "strokeWidth",
  });
  dot.append(
    svgEl("circle", {
      cx: "5",
      cy: "5",
      r: "3.2",
      fill: "#667587",
    }),
  );
  defs.append(arrow, dot);
  els.graphSvg.append(defs);
}

function renderFrame(frame, focus, onSelect) {
  const selected =
    (state.selected?.type === "area" && state.selected.id === frame.area_id)
    || (state.selected?.type === "node" && state.selected.id === frame.area_id);
  const muted =
    focus.hasFocus &&
    focus.regions.size > 0 &&
    !focus.regions.has(frame.id);
  const group = svgEl("g", {
    class: classNames(
      "area-frame",
      frame.context && "context",
      selected && "selected",
      muted && "muted",
    ),
    "data-area-frame-id": frame.id,
    ...(frame.area_id ? { tabindex: "0", role: "button", "aria-label": `Inspect Semantic area: ${frame.label}` } : {}),
  });
  const palette = frame.area_id ? paletteForArea(frame.area_id) : null;
  group.style.setProperty(
    "--frame-fill",
    frame.external
      ? "rgb(238 241 244 / 67%)"
      : palette?.frame || "rgb(255 255 255 / 55%)",
  );
  group.style.setProperty(
    "--frame-stroke",
    frame.external ? "#8c98a5" : palette?.stroke || "#91a0af",
  );
  group.append(
    svgEl("rect", {
      x: round(frame.x),
      y: round(frame.y),
      width: round(frame.width),
      height: round(frame.height),
    }),
  );
  const label = svgEl("text", {
    class: "frame-label",
    x: round(frame.x + 16),
    y: round(frame.y + 25),
  });
  label.textContent = frame.label;
  const count = svgEl("text", {
    class: "frame-count",
    x: round(frame.x + 16),
    y: round(frame.y + 41),
  });
  if (frame.external) {
    count.textContent =
      `${frame.node_count || 0} external/unresolved endpoint` +
      `${frame.node_count === 1 ? "" : "s"}`;
  } else if (frame.context) {
    count.textContent =
      `${frame.node_count || 0} connected definition` +
      `${frame.node_count === 1 ? "" : "s"}`;
  } else {
    count.textContent =
      `${frame.node_count || 0} definition` +
      `${frame.node_count === 1 ? "" : "s"}`;
  }
  group.append(label, count);
  if (frame.area_id) activate(group, () => onSelect({ type: "area", id: frame.area_id }), false);
  return group;
}

function renderEdge(edge, geometry, model, styles, onSelect) {
  const context = model.contextEdgeIds.has(edge.id);
  const attributes = edgeMarkerAttributes(edge.direction);
  const group = svgEl("g", { "data-edge-group-id": edge.id });
  const path = svgEl("path", {
    class: classNames(
      "edge-path",
      edge.seam && "seam",
      edge.derived && "derived",
      context && "context",
      styles.focused && "highlighted",
      styles.selected && "selected",
      styles.muted && "muted",
    ),
    d: geometry.d,
    "data-edge-id": edge.id,
    ...attributes,
  });
  const hit = svgEl("path", {
    class: "edge-hit",
    d: geometry.d,
    "data-edge-id": edge.id,
    tabindex: "0",
    role: "button",
    "aria-label": relationshipAriaLabel(edge),
  });
  const select = (event) => {
    event.stopPropagation();
    onSelect({ type: "edge", id: edge.id });
  };
  hit.addEventListener("click", select);
  hit.addEventListener("keydown", (event) => {
    if (event.key === "Enter" || event.key === " ") {
      event.preventDefault();
      select(event);
    }
  });
  group.append(path, hit);
  return group;
}

function edgeMarkerAttributes(direction) {
  const value = String(direction || "directed").toLowerCase();
  if (
    ["none", "undirected", "non-directional"].some((term) =>
      value.includes(term),
    )
  ) {
    return {};
  }
  if (
    ["symmetric", "bidirectional", "both"].some((term) =>
      value.includes(term),
    )
  ) {
    return {
      "marker-start": "url(#arrow)",
      "marker-end": "url(#arrow)",
    };
  }
  return {
    "marker-start": "url(#origin-dot)",
    "marker-end": "url(#arrow)",
  };
}

function renderEdgeLabel(edge, geometry, styles, onSelect) {
  const { label, width, height } = edgeLabelMetrics(edge);
  const group = svgEl("g", {
    class: classNames(
      "edge-label",
      styles.focused && "highlighted",
      styles.selected && "selected",
      styles.muted && "muted",
    ),
    transform:
      `translate(${round(geometry.label.x)} ${round(geometry.label.y)})`,
    "data-edge-label-id": edge.id,
    tabindex: "0",
    role: "button",
    "aria-label": relationshipAriaLabel(edge),
  });
  group.append(
    svgEl("rect", { x: -width / 2, y: -11, width, height }),
  );
  const text = svgEl("text", {
    x: 0,
    y: 3,
    "text-anchor": "middle",
  });
  text.textContent = label;
  group.append(text);
  const select = (event) => {
    event.stopPropagation();
    onSelect({ type: "edge", id: edge.id });
  };
  group.addEventListener("click", select);
  group.addEventListener("keydown", (event) => {
    if (event.key === "Enter" || event.key === " ") {
      event.preventDefault();
      select(event);
    }
  });
  return group;
}

function renderNode(
  node,
  point,
  model,
  focus,
  { onNodePointerDown, onSelect },
) {
  const context = model.contextNodeIds.has(node.id);
  const syntheticContext = context && !isDefinitionNode(node);
  const unresolved = model.unresolvedNodeIds.has(node.id);
  const typeLabel = nodeTypeLabel(node);
  const focused = focus.nodes.has(node.id);
  const selected =
    state.selected?.type === "node" && state.selected.id === node.id;
  const muted = focus.hasFocus && !focused && !selected;
  const palette = syntheticContext
    ? { fill: "#f2f4f6", stroke: "#8793a0" }
    : paletteForArea(node.area_id);
  const group = svgEl("g", {
    class: classNames(
      "node",
      context && "context",
      context && !syntheticContext && "area-context",
      syntheticContext && "synthetic-context",
      unresolved && "unresolved",
      focused && "highlighted",
      selected && "selected",
      muted && "muted",
    ),
    transform: `translate(${round(point.x)} ${round(point.y)})`,
    "data-node-id": node.id,
    tabindex: "0",
    role: "button",
    "aria-label": nodeAccessibilityLabel(node),
  });
  group.style.setProperty("--node-fill", palette.fill);
  group.style.setProperty("--node-stroke", palette.stroke);
  group.append(
    svgEl("rect", {
      width: NODE_SIZE.width,
      height: NODE_SIZE.height,
    }),
  );

  const kicker = svgEl("text", {
    class: "node-kicker",
    x: 12,
    y: 16,
  });
  kicker.textContent = truncate(node.handle || typeLabel, 32);
  group.append(kicker);
  const lines = wrapText(node.label || node.name || node.id, 31, 2);
  lines.forEach((line, index) => {
    const text = svgEl("text", {
      class: "node-title",
      x: 12,
      y: 37 + index * 15,
    });
    text.textContent = line;
    group.append(text);
  });

  group.addEventListener("click", (event) => {
    event.stopPropagation();
    onSelect({ type: "node", id: node.id });
  });
  group.addEventListener("keydown", (event) => {
    if (event.key === "Enter" || event.key === " ") {
      event.preventDefault();
      onSelect({ type: "node", id: node.id });
    }
  });
  group.addEventListener("pointerdown", (event) => {
    onNodePointerDown({ event, group, node, point });
  });
  return group;
}

function renderEmptyGraph(onActivateArea) {
  const group = svgEl("g", { class: "empty-state" });
  const title = svgEl("text", {
    class: "empty-title",
    x: 500,
    y: 257,
  });
  title.textContent = "Choose a semantic area";
  const copy = svgEl("text", {
    class: "empty-copy",
    x: 500,
    y: 284,
  });
  copy.textContent =
    "The explorer starts empty so investigation remains intentional.";
  const copyTwo = svgEl("text", {
    class: "empty-copy",
    x: 500,
    y: 304,
  });
  copyTwo.textContent = "Select an area at left, or open one here.";
  group.append(title, copy, copyTwo);

  const areas = state.graph.areas.slice(0, 4);
  const width = 190;
  const gap = 12;
  const total = areas.length * width + Math.max(0, areas.length - 1) * gap;
  areas.forEach((area, index) => {
    const x = 500 - total / 2 + index * (width + gap);
    const chip = svgEl("g", {
      transform: `translate(${x} 340)`,
      tabindex: "0",
      role: "button",
      "aria-label": `Show ${area.label}`,
      "data-empty-area-id": area.id,
      style: "cursor: pointer",
    });
    chip.append(
      svgEl("rect", { class: "empty-chip", width, height: 42 }),
    );
    const label = svgEl("text", {
      class: "empty-chip-text",
      x: width / 2,
      y: 26,
    });
    label.textContent = truncate(area.label, 27);
    chip.append(label);
    const activate = (event) => {
      event.stopPropagation();
      onActivateArea(area.id);
    };
    chip.addEventListener("click", activate);
    chip.addEventListener("keydown", (event) => {
      if (event.key === "Enter" || event.key === " ") {
        event.preventDefault();
        activate(event);
      }
    });
    group.append(chip);
  });
  els.graphSvg.append(group);
}

function paletteForArea(areaId) {
  const index = state.graph.areas.findIndex((area) => area.id === areaId);
  return areaPalette(Math.max(0, index), areaId);
}
