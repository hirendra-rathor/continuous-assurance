const defaultNodeSize = Object.freeze({ width: 240, height: 96 });

export function computeRegionGridLayout(
  model,
  manualPositions = new Map(),
  options = {},
) {
  const nodeSize = options.nodeSize || defaultNodeSize;
  const positions = new Map();
  const regionSlots = new Map();
  const nodeMap = new Map(model.nodes.map((node) => [node.id, node]));
  const regionGap = options.regionGap || 150;
  const regionPadding = options.regionPadding || 54;
  const columnGap = options.columnGap || 74;
  const rowGap = options.rowGap || 84;
  const margin = options.margin || 80;
  let nextX = margin;

  for (const region of model.activeRegions) {
    const regionNodeIds = model.nodes
      .filter((node) => model.nodeRegions.get(node.id) === region.id)
      .map((node) => node.id);
    const lanes = laneNodesForRegion(
      regionNodeIds,
      model.edges,
      nodeMap,
      options.nodeSortLabel,
    );
    const laneSizes = lanes.map((lane) => ({
      width: Math.max(
        ...lane.map((id) => sizeForNode(id, nodeSize, options).width),
        nodeSize.width,
      ),
      height: lane.reduce(
        (height, id, index) => (
          height
          + sizeForNode(id, nodeSize, options).height
          + (index ? rowGap : 0)
        ),
        0,
      ),
    }));
    const laneCount = Math.max(laneSizes.length, 1);
    const regionWidth = (
      regionPadding * 2
      + laneSizes.reduce((width, size) => width + size.width, 0)
      + (laneCount - 1) * columnGap
    );
    const regionHeight = Math.max(
      options.minimumRegionHeight || 420,
      regionPadding * 2 + Math.max(
        ...laneSizes.map((size) => size.height),
        nodeSize.height,
      ),
    );
    regionSlots.set(region.id, {
      ...region,
      x: nextX + 18,
      y: margin + 18,
      width: regionWidth - 36,
      height: regionHeight + 18,
    });

    let laneX = nextX + regionPadding;
    lanes.forEach((lane, laneIndex) => {
      const laneHeight = laneSizes[laneIndex].height;
      const startY = margin + Math.max(
        regionPadding,
        (regionHeight - laneHeight) / 2,
      );
      let nodeY = startY;
      lane.forEach((id) => {
        positions.set(id, {
          x: laneX,
          y: nodeY,
        });
        nodeY += sizeForNode(id, nodeSize, options).height + rowGap;
      });
      laneX += laneSizes[laneIndex].width + columnGap;
    });
    nextX += regionWidth + regionGap;
  }

  for (const [id, point] of manualPositions.entries()) {
    if (positions.has(id) && isFinitePoint(point)) {
      positions.set(id, { x: point.x, y: point.y });
    }
  }
  return { positions, regionSlots };
}

export function regionFrames(model, positions, regionSlots, options = {}) {
  const nodeSize = options.nodeSize || defaultNodeSize;
  const paddingX = options.framePaddingX || 36;
  const paddingY = options.framePaddingY || 44;
  const frames = [];
  for (const region of model.activeRegions) {
    const ownedNodes = model.nodes.filter(
      (node) => (
        model.nodeRegions.get(node.id) === region.id
        && positions.has(node.id)
      ),
    );
    if (!ownedNodes.length) {
      const slot = regionSlots.get(region.id);
      if (slot) frames.push({ ...slot, ...region });
      continue;
    }
    const xs = [];
    const ys = [];
    for (const node of ownedNodes) {
      const point = positions.get(node.id);
      const size = sizeForNode(
        node.id,
        nodeSize,
        options,
      );
      xs.push(point.x, point.x + size.width);
      ys.push(point.y, point.y + size.height);
    }
    frames.push({
      ...region,
      x: Math.min(...xs) - paddingX,
      y: Math.min(...ys) - paddingY,
      width: Math.max(...xs) - Math.min(...xs) + paddingX * 2,
      height: Math.max(...ys) - Math.min(...ys) + paddingY * 2,
    });
  }
  return frames;
}

function laneNodesForRegion(nodeIds, edges, nodeMap, nodeSortLabel) {
  if (!nodeIds.length) return [[]];
  const nodeSet = new Set(nodeIds);
  const depth = new Map(nodeIds.map((id) => [id, 0]));
  const localEdges = edges.filter(
    (edge) => nodeSet.has(edge.source) && nodeSet.has(edge.target),
  );
  const maximumLane = Math.min(4, Math.max(1, Math.ceil(Math.sqrt(nodeIds.length))));

  for (let pass = 0; pass < nodeIds.length + 2; pass += 1) {
    for (const edge of localEdges) {
      const nextDepth = Math.min(
        maximumLane - 1,
        (depth.get(edge.source) || 0) + 1,
      );
      if (nextDepth > (depth.get(edge.target) || 0)) {
        depth.set(edge.target, nextDepth);
      }
    }
  }

  const lanes = Array.from({ length: maximumLane }, () => []);
  for (const id of nodeIds) lanes[depth.get(id) || 0].push(id);
  for (const lane of lanes) {
    lane.sort((left, right) => (
      sortLabel(left, nodeMap, nodeSortLabel)
        .localeCompare(sortLabel(right, nodeMap, nodeSortLabel))
    ));
  }
  return lanes.filter((lane) => lane.length > 0);
}

function sortLabel(id, nodeMap, nodeSortLabel) {
  const node = nodeMap.get(id);
  if (nodeSortLabel) return String(nodeSortLabel(node) || id);
  return String(node?.label || node?.metadata?.label || node?.id || id);
}

function isFinitePoint(point) {
  return point && Number.isFinite(point.x) && Number.isFinite(point.y);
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
