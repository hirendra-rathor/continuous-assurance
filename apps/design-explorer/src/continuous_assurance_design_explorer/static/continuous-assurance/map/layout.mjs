// Choose compact columns from the full inventory so disclosure cannot move anchors.
import { children, visibleNodes } from './model.mjs';

const COLUMN_WIDTH = 460;
const COLUMN_GAP = 24;
const PERSPECTIVE_GAP = 48;
const SINGLE_COLUMN_FACET_LIMIT = 8;

export function comparePerspectives(a, b, order) {
  const rank = node => { const index = order.indexOf(node.area_id); return index < 0 ? order.length : index; };
  return rank(a) - rank(b) || (a.area_id || '').localeCompare(b.area_id || '') || a.id.localeCompare(b.id);
}

export function layoutScene(scene, order = []) {
  const nodes = visibleNodes(scene);
  const perspectives = Object.values(scene.nodes).filter(n => n.node_kind === 'perspective').sort((a, b) =>
    comparePerspectives(a, b, order));
  const boxes = new Map();
  const frames = [];
  const drawOrder = [];
  const visible = new Set(nodes.map(node => node.id));
  let nextX = 0;
  perspectives.forEach(perspective => {
    const facetCount = (scene.facetsByPerspective[perspective.id] || []).length;
    const populatedKinds = children(scene, perspective.id).filter(kind => children(scene, kind.id).length).length;
    const columnCount = facetCount > SINGLE_COLUMN_FACET_LIMIT && populatedKinds > 1 ? 2 : 1;
    const width = COLUMN_WIDTH + (columnCount - 1) * (COLUMN_WIDTH - 32 + COLUMN_GAP);
    const x = nextX;
    nextX += width + PERSPECTIVE_GAP;
    if (!visible.has(perspective.id)) return;
    const local = [];
    const place = (node, x, y, width) => {
      const descendants = children(scene, node.id).filter(child => visible.has(child.id));
      const box = { x, y, width, height: node.node_kind === 'perspective' ? 104 : 66 };
      local.push([node, box]);
      const columns = node.node_kind === 'perspective' ? columnCount : 1;
      const childWidth = node.node_kind === 'perspective' ? COLUMN_WIDTH - 32 : width - 32;
      let rowHeight = 0;
      descendants.forEach((child, childIndex) => {
        const column = childIndex % columns;
        if (column === 0 && childIndex) { box.height += rowHeight + 12; rowHeight = 0; }
        const height = place(child, x + 16 + column * (childWidth + COLUMN_GAP), y + box.height, childWidth);
        rowHeight = Math.max(rowHeight, height);
      });
      if (descendants.length) box.height += rowHeight + 16;
      return box.height;
    };
    place(perspective, 0, 0, width);
    const frame = { id: perspective.id, x, y: 0, width, height: local[0][1].height };
    // Paint containing frames before children, regardless of API record order.
    drawOrder.push(...local.map(([node]) => node));
    frames.push(frame); boxes.set(perspective.id, frame);
    for (const [node, box] of local.slice(1)) boxes.set(node.id, { ...box, x: frame.x + box.x, y: frame.y + box.y });
  });
  return { nodes: drawOrder, boxes, frames, bounds: boundsFor([...boxes.values()]) };
}

export function boundsFor(boxes) {
  if (!boxes.length) return { x: 0, y: 0, width: 1000, height: 700 };
  const x = Math.min(...boxes.map(b => b.x)) - 60;
  const y = Math.min(...boxes.map(b => b.y)) - 60;
  return { x, y, width: Math.max(...boxes.map(b => b.x + b.width)) - x + 60,
    height: Math.max(...boxes.map(b => b.y + b.height)) - y + 60 };
}

export function fitBounds(bounds, width, height) {
  if (!(width > 0 && height > 0)) return bounds;
  const ratio = width / height;
  const w = Math.max(bounds.width, bounds.height * ratio), h = w / ratio;
  return { x: bounds.x - (w - bounds.width) / 2, y: bounds.y - (h - bounds.height) / 2, width: w, height: h };
}
