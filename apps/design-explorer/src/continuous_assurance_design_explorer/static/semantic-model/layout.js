import { NODE_SIZE, truncate, FACET_HEADER as HEADER, INTERNAL_ROW_HEIGHT } from "./layout_primitives.js";

export { NODE_SIZE, truncate };

const PAD = 24;
const GAP = 32;
const AREA_GAP = 96;

// Every kind keeps its authored owner. Container sizes follow their visible children.
export function computeLayout(model, manualPositions = new Map()) {
  const positions = new Map(), sizes = new Map(), regionSlots = new Map();
  let nextX = 48;
  for (const region of model.activeRegions) {
    const nodes = model.nodes.filter(node => model.nodeRegions.get(node.id) === region.id);
    const facets = nodes.filter(node => node.kind === "facet-kind");
    const children = facet => nodes.filter(node => model.aspectOwners?.get(node.id) === facet.id);
    const loose = nodes.filter(node => !["facet-kind", "semantic-area"].includes(node.kind)
      && !model.aspectOwners?.has(node.id));
    const blocks = [...facets.map(facet => {
      const aspects = children(facet);
      const columns = aspects.length > 1 ? 2 : 1;
      const rows = Math.ceil(aspects.length / columns);
      const internalHeight = (model.internalCounts?.get(facet.id) || 0) * INTERNAL_ROW_HEIGHT;
      return { node: facet, aspects, columns,
        width: Math.max(330, PAD * 2 + columns * NODE_SIZE.width + (columns - 1) * 20),
        height: HEADER + (rows ? rows * (NODE_SIZE.height + 16) - 16 + PAD
          : internalHeight ? internalHeight + PAD : 12) };
    }), ...loose.map(node => ({ node, aspects: [], columns: 1, ...NODE_SIZE }))];
    const columns = region.context ? 1 : Math.min(2, Math.max(1, blocks.length));
    const columnWidth = Math.max(330, ...blocks.map(block => block.width));
    let rowY = 48 + HEADER;
    let rowHeight = 0;
    blocks.forEach((block, index) => {
      const column = index % columns;
      if (column === 0 && index) { rowY += rowHeight + GAP; rowHeight = 0; }
      const point = { x: nextX + PAD + column * (columnWidth + GAP), y: rowY };
      positions.set(block.node.id, point);
      sizes.set(block.node.id, { width: block.width, height: block.height });
      block.aspects.forEach((node, childIndex) => {
        positions.set(node.id, {
          x: point.x + PAD + childIndex % block.columns * (NODE_SIZE.width + 20),
          y: point.y + HEADER + Math.floor(childIndex / block.columns) * (NODE_SIZE.height + 16),
        });
        sizes.set(node.id, NODE_SIZE);
      });
      rowHeight = Math.max(rowHeight, block.height);
    });
    const frame = { ...region, x: nextX, y: 48,
      width: PAD * 2 + columns * columnWidth + (columns - 1) * GAP,
      height: Math.max(130, rowY - 48 + rowHeight + PAD) };
    regionSlots.set(region.id, frame);
    const area = nodes.find(node => node.kind === "semantic-area");
    if (area) { positions.set(area.id, { x: frame.x, y: frame.y }); sizes.set(area.id, frame); }
    nextX += frame.width + AREA_GAP;
  }
  // Only leaf positions are persisted. A drag cannot move an Aspect outside its Facet.
  for (const [id, point] of manualPositions) {
    const constrained = constrainNode(model, id, point, positions, sizes, regionSlots);
    if (constrained) positions.set(id, constrained);
  }
  return { positions, sizes, regionSlots };
}

export function constrainAspect(point, frame) {
  if (!isFinitePoint(point) || !isFinitePoint(frame)
    || !Number.isFinite(frame.width) || !Number.isFinite(frame.height)
    || frame.width < PAD * 2 + NODE_SIZE.width || frame.height < HEADER + PAD + NODE_SIZE.height) return null;
  return {
    x: Math.max(frame.x + PAD, Math.min(point.x, frame.x + frame.width - PAD - NODE_SIZE.width)),
    y: Math.max(frame.y + HEADER, Math.min(point.y, frame.y + frame.height - PAD - NODE_SIZE.height)),
  };
}

export function constrainNode(model, id, point, positions, sizes, regionSlots) {
  const node = model.nodes.find(node => node.id === id);
  if (!node || ["facet-kind", "semantic-area"].includes(node.kind) || !positions.has(id)) return null;
  const owner = model.aspectOwners?.get(id);
  const frame = owner ? { ...positions.get(owner), ...sizes.get(owner) }
    : regionSlots.get(model.nodeRegions.get(id));
  return constrainAspect(point, frame);
}

function isFinitePoint(point) {
  return Number.isFinite(point?.x) && Number.isFinite(point?.y);
}

export function regionFrames(model, _positions, regionSlots) {
  return model.activeRegions.map(region => regionSlots.get(region.id)).filter(Boolean);
}

export function wrapText(
  value,
  maxCharacters = 29,
  maxLines = 2,
) {
  const text = String(value || "").trim();
  if (!text) return [""];
  const words = text.split(/\s+/);
  const lines = [];
  let current = "";
  for (const word of words) {
    const candidate = current ? `${current} ${word}` : word;
    if (candidate.length <= maxCharacters || !current) {
      current = candidate;
    } else {
      lines.push(current);
      current = word;
      if (lines.length === maxLines - 1) break;
    }
  }
  if (current && lines.length < maxLines) {
    const consumed =
      lines.join(" ").length + (lines.length ? 1 : 0);
    const remaining = text.slice(consumed).trim();
    lines.push(
      truncate(remaining || current, maxCharacters),
    );
  }
  return lines.slice(0, maxLines);
}
