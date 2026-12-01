import { elementByData, svgEl } from "/visualizer-core/dom.js";

export function createGraphLayers(svg) {
  svg.replaceChildren();
  const definitions = svgEl("defs");
  const frames = svgEl("g", { class: "region-frames" });
  const edges = svgEl("g", { class: "edges" });
  const labels = svgEl("g", { class: "edge-labels" });
  const nodes = svgEl("g", { class: "nodes" });
  svg.append(definitions, frames, edges, labels, nodes);
  return { definitions, frames, edges, labels, nodes };
}

export function addDirectionalMarkers(definitions, markers) {
  for (const markerSpec of markers) {
    if (markerSpec.startId) {
      const start = svgEl("marker", {
        id: markerSpec.startId,
        viewBox: "0 0 10 10",
        refX: "5",
        refY: "5",
        markerWidth: "6",
        markerHeight: "6",
        orient: "auto",
      });
      start.append(svgEl("circle", {
        cx: "5",
        cy: "5",
        r: "4",
        fill: markerSpec.color,
      }));
      definitions.append(start);
    }
    const end = svgEl("marker", {
      id: markerSpec.endId,
      viewBox: "0 0 10 10",
      refX: "9",
      refY: "5",
      markerWidth: "7",
      markerHeight: "7",
      orient: "auto-start-reverse",
    });
    end.append(svgEl("path", {
      d: "M 0 0 L 10 5 L 0 10 z",
      fill: markerSpec.color,
    }));
    definitions.append(end);
  }
}

export function createRegionFrame(frame, options = {}) {
  const group = svgEl("g", {
    class: options.className || "region-frame",
    "data-region-frame-id": frame.id,
  });
  group.append(svgEl("rect", {
    x: frame.x,
    y: frame.y,
    width: frame.width,
    height: frame.height,
  }));
  const label = svgEl("text", {
    x: frame.x + 14,
    y: frame.y + 24,
  });
  label.textContent = frame.label;
  group.append(label);
  return group;
}

export function createEdgePath(edge, route, options = {}) {
  const path = svgEl("path", {
    class: options.className || "edge-path",
    d: route.d,
    "marker-start": options.markerStart
      ? `url(#${options.markerStart})`
      : null,
    "marker-end": options.markerEnd
      ? `url(#${options.markerEnd})`
      : null,
    "data-edge-id": edge.id,
  });
  if (options.onSelect) {
    path.addEventListener("click", (event) => {
      event.stopPropagation();
      options.onSelect(edge);
    });
  }
  return path;
}

export function createEdgeLabel(edge, route, options = {}) {
  const label = route.label;
  const group = svgEl("g", {
    class: options.className || "edge-label",
    "data-edge-label-id": edge.id,
  });
  group.append(svgEl("rect", {
    x: label.x - label.width / 2,
    y: label.y - label.height / 2,
    width: label.width,
    height: label.height,
  }));
  const text = svgEl("text", {
    x: label.x,
    y: label.y + 3,
    "text-anchor": "middle",
  });
  text.textContent = label.label;
  group.append(text);
  if (options.onSelect) {
    group.addEventListener("click", (event) => {
      event.stopPropagation();
      options.onSelect(edge);
    });
  }
  return group;
}

export function updateNodePosition(svg, nodeId, point) {
  const node = elementByData(svg, "g.node", "data-node-id", nodeId);
  node?.setAttribute("transform", `translate(${point.x}, ${point.y})`);
}

export function updateEdgeRoute(svg, edgeId, route) {
  const path = elementByData(svg, "path.edge-path", "data-edge-id", edgeId);
  path?.setAttribute("d", route.d);
  const labelGroup = elementByData(
    svg,
    "g.edge-label",
    "data-edge-label-id",
    edgeId,
  );
  if (!labelGroup) return;
  const rectangle = labelGroup.querySelector("rect");
  const text = labelGroup.querySelector("text");
  rectangle?.setAttribute("x", String(route.label.x - route.label.width / 2));
  rectangle?.setAttribute("y", String(route.label.y - route.label.height / 2));
  rectangle?.setAttribute("width", String(route.label.width));
  rectangle?.setAttribute("height", String(route.label.height));
  text?.setAttribute("x", String(route.label.x));
  text?.setAttribute("y", String(route.label.y + 3));
}
