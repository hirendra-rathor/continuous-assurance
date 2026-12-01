import { truncate } from "/visualizer-core/strings.js";

const defaultNodeSize = Object.freeze({ width: 240, height: 96 });
const parallelLaneGap = 84;
const parallelLabelStep = 0.1;
const parallelLabelGap = 10;
const minimumLabelCurveWeight = 4 * 0.28 * 0.72;
const labelHeight = 22;
const labelMaxWidth = 208;
const labelNudge = 14;

export function parallelOffsets(edges, options = {}) {
  const groups = new Map();
  for (const edge of edges) {
    const canonical = canonicalEndpoints(edge);
    const key = `${canonical.source}\u0000${canonical.target}`;
    if (!groups.has(key)) groups.set(key, { canonical, edges: [] });
    groups.get(key).edges.push(edge);
  }

  const offsets = new Map();
  for (const { canonical, edges: group } of groups.values()) {
    const ordered = [...group].sort((left, right) => {
      const contentOrder = typeof options.compareEdges === "function"
        ? options.compareEdges(left, right)
        : compareText(edgeLabel(left, options), edgeLabel(right, options));
      return (
        edgeOrientation(left, canonical) - edgeOrientation(right, canonical)
        || contentOrder
        || compareText(left.id, right.id)
      );
    });
    const lanePositions = [0];
    for (let index = 1; index < ordered.length; index += 1) {
      const previousWidth = edgeLabelMetrics(ordered[index - 1], options).width;
      const currentWidth = edgeLabelMetrics(ordered[index], options).width;
      const labelSafeGap = (
        previousWidth / 2 + currentWidth / 2 + parallelLabelGap
      ) / minimumLabelCurveWeight;
      lanePositions.push(
        lanePositions[index - 1] + Math.max(parallelLaneGap, labelSafeGap),
      );
    }
    const midpoint = (
      lanePositions[0] + lanePositions[lanePositions.length - 1]
    ) / 2;
    ordered.forEach((edge, index) => {
      const lane = index - (ordered.length - 1) / 2;
      offsets.set(edge.id, {
        distance: lanePositions[index] - midpoint,
        index,
        count: ordered.length,
        lane,
        orientation: edgeOrientation(edge, canonical),
        labelT: clamp(0.5 + lane * parallelLabelStep, 0.28, 0.72),
      });
    });
  }
  return offsets;
}

export function edgeLabelMetrics(edge, options = {}) {
  const label = truncate(edgeLabel(edge, options), options.labelMaxLength || 32);
  return {
    label,
    width: Math.min(
      options.labelMaxWidth || labelMaxWidth,
      Math.max(options.labelMinWidth || 58, label.length * 5.7 + 18),
    ),
    height: options.labelHeight || labelHeight,
  };
}

export function edgeGeometry(
  edge,
  positions,
  parallel = { distance: 0, index: 0, count: 1 },
  options = {},
) {
  const sourceId = edge.source;
  const targetId = edge.target;
  const source = positions.get(sourceId);
  const target = positions.get(targetId);
  if (!source || !target) return null;

  const nodeSize = options.nodeSize || defaultNodeSize;
  const sourceSize = sizeForNode(sourceId, nodeSize, options);
  const targetSize = sizeForNode(targetId, nodeSize, options);
  const metrics = edgeLabelMetrics(edge, options);
  if (sourceId === targetId) {
    const loopIndex = Number.isFinite(parallel.index) ? parallel.index : 0;
    const lift = 82 + loopIndex * 56;
    const reach = 72 + loopIndex * 48;
    const start = {
      x: source.x + sourceSize.width
        * Math.min(0.84, 0.58 + loopIndex * 0.045),
      y: source.y,
    };
    const end = {
      x: source.x + sourceSize.width,
      y: source.y + sourceSize.height
        * Math.min(0.72, 0.32 + loopIndex * 0.055),
    };
    return {
      d: `M ${start.x} ${start.y} C ${start.x + reach} ${start.y - lift}, ${end.x + reach} ${end.y - lift}, ${end.x} ${end.y}`,
      curve: {
        kind: "cubic",
        points: [
          start,
          { x: start.x + reach, y: start.y - lift },
          { x: end.x + reach, y: end.y - lift },
          end,
        ],
      },
      label: {
        x: source.x + sourceSize.width + reach * 0.62,
        y: source.y - lift * 0.64,
        ...metrics,
      },
      distance: reach,
    };
  }

  const sourceCenter = center(source, sourceSize);
  const targetCenter = center(target, targetSize);
  const vector = {
    x: targetCenter.x - sourceCenter.x,
    y: targetCenter.y - sourceCenter.y,
  };
  const length = Math.max(1, Math.hypot(vector.x, vector.y));
  const normal = { x: -vector.y / length, y: vector.x / length };
  const orientation = parallel.orientation
    || (compareText(sourceId, targetId) <= 0 ? 1 : -1);
  const canonicalNormal = {
    x: normal.x * orientation,
    y: normal.y * orientation,
  };
  const start = rectangleAnchor(source, vector.x, vector.y, sourceSize);
  const end = rectangleAnchor(target, -vector.x, -vector.y, targetSize);
  const offset = parallel.distance || 0;
  const control = {
    x: (start.x + end.x) / 2 + canonicalNormal.x * offset * 2,
    y: (start.y + end.y) / 2 + canonicalNormal.y * offset * 2,
  };
  const canonicalLabelT = Number.isFinite(parallel.labelT)
    ? parallel.labelT
    : 0.5;
  const labelT = orientation === 1 ? canonicalLabelT : 1 - canonicalLabelT;
  const labelPoint = quadraticPoint(start, control, end, labelT);
  const nudge = offset === 0 ? -labelNudge : Math.sign(offset) * labelNudge;
  return {
    d: `M ${start.x} ${start.y} Q ${control.x} ${control.y}, ${end.x} ${end.y}`,
    curve: {
      kind: "quadratic",
      points: [start, control, end],
    },
    label: {
      x: labelPoint.x + canonicalNormal.x * nudge,
      y: labelPoint.y + canonicalNormal.y * nudge,
      ...metrics,
    },
    distance: offset,
  };
}

export function graphBounds(
  nodes,
  positions,
  frames,
  routes = new Map(),
  options = {},
) {
  if (!nodes.length && !frames.length) {
    return { x: 0, y: 0, width: 1000, height: 700 };
  }
  const nodeSize = options.nodeSize || defaultNodeSize;
  const xs = [];
  const ys = [];
  for (const node of nodes) {
    const point = positions.get(node.id);
    if (!point) continue;
    const size = sizeForNode(node.id, nodeSize, options);
    xs.push(point.x, point.x + size.width);
    ys.push(point.y, point.y + size.height);
  }
  for (const frame of frames) {
    xs.push(frame.x, frame.x + frame.width);
    ys.push(frame.y, frame.y + frame.height);
  }
  if (!xs.length || !ys.length) {
    return { x: 0, y: 0, width: 1000, height: 700 };
  }

  let hasRoutes = false;
  let maximumRouteDistance = 0;
  for (const route of routes.values()) {
    if (!route) continue;
    hasRoutes = true;
    const distance = Math.abs(Number(route?.distance) || 0);
    if (Number.isFinite(distance)) {
      maximumRouteDistance = Math.max(maximumRouteDistance, distance);
    }
  }
  const routePadding = hasRoutes
    ? maximumRouteDistance
      + (options.labelMaxWidth ?? labelMaxWidth) / 2
      + labelNudge
    : 0;
  const padding = Math.max(
    options.minimumPadding ?? 220,
    routePadding,
  );
  const minX = Math.min(...xs) - padding;
  const minY = Math.min(...ys) - padding;
  const maxX = Math.max(...xs) + padding;
  const maxY = Math.max(...ys) + padding;
  return {
    x: minX,
    y: minY,
    width: Math.max(options.minimumWidth || 700, maxX - minX),
    height: Math.max(options.minimumHeight || 420, maxY - minY),
  };
}

export function sampleRoute(route, steps = 32) {
  const curve = route?.curve;
  if (
    !curve
    || !["quadratic", "cubic"].includes(curve.kind)
    || !Array.isArray(curve.points)
  ) {
    return [];
  }
  const expectedPoints = curve.kind === "cubic" ? 4 : 3;
  if (curve.points.length !== expectedPoints) return [];
  const stepCount = Math.max(1, Math.floor(Number(steps) || 0));
  return Array.from(
    { length: stepCount + 1 },
    (_, index) => curvePoint(curve, index / stepCount),
  );
}

function canonicalEndpoints(edge) {
  if (compareText(edge.source, edge.target) <= 0) {
    return { source: edge.source, target: edge.target };
  }
  return { source: edge.target, target: edge.source };
}

function edgeOrientation(edge, canonical) {
  if (edge.source === edge.target) return 1;
  return edge.source === canonical.source && edge.target === canonical.target
    ? 1
    : -1;
}

function edgeLabel(edge, options) {
  return options.edgeLabel?.(edge)
    || edge.metadata?.label
    || edge.relationship
    || edge.id
    || "";
}

function rectangleAnchor(point, dx, dy, nodeSize) {
  const centerPoint = center(point, nodeSize);
  const scale = 1 / Math.max(
    Math.abs(dx) / (nodeSize.width / 2),
    Math.abs(dy) / (nodeSize.height / 2),
    0.0001,
  );
  return {
    x: centerPoint.x + dx * scale,
    y: centerPoint.y + dy * scale,
  };
}

function center(point, nodeSize) {
  return {
    x: point.x + nodeSize.width / 2,
    y: point.y + nodeSize.height / 2,
  };
}

function sizeForNode(id, fallback, options) {
  const candidate = options.nodeSizeFor?.(id);
  return {
    width: positiveSize(candidate?.width, fallback.width),
    height: positiveSize(candidate?.height, fallback.height),
  };
}

function positiveSize(value, fallback) {
  return Number.isFinite(value) && value > 0 ? value : fallback;
}

function quadraticPoint(start, control, end, t) {
  const remaining = 1 - t;
  return {
    x: remaining * remaining * start.x
      + 2 * remaining * t * control.x
      + t * t * end.x,
    y: remaining * remaining * start.y
      + 2 * remaining * t * control.y
      + t * t * end.y,
  };
}

function curvePoint(curve, t) {
  const inverse = 1 - t;
  if (curve.kind === "cubic") {
    const [start, first, second, end] = curve.points;
    return {
      x:
        inverse ** 3 * start.x
        + 3 * inverse ** 2 * t * first.x
        + 3 * inverse * t ** 2 * second.x
        + t ** 3 * end.x,
      y:
        inverse ** 3 * start.y
        + 3 * inverse ** 2 * t * first.y
        + 3 * inverse * t ** 2 * second.y
        + t ** 3 * end.y,
    };
  }
  const [start, control, end] = curve.points;
  return quadraticPoint(start, control, end, t);
}

function compareText(left, right) {
  return String(left || "").localeCompare(String(right || ""));
}

function clamp(value, minimum, maximum) {
  return Math.min(maximum, Math.max(minimum, value));
}
