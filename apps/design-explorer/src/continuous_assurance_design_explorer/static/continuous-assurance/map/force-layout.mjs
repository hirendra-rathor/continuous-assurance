// Deterministic spring placement for rectangular cards. Connected components
// settle independently, then pack together; no simulation runs during inspection.
const GAP = 48;
const byId = (a, b) => a.id.localeCompare(b.id);
const extent = boxes => {
  const x = Math.min(...boxes.map(box => box.x)), y = Math.min(...boxes.map(box => box.y));
  return { x, y, width: Math.max(...boxes.map(box => box.x + box.width)) - x,
    height: Math.max(...boxes.map(box => box.y + box.height)) - y };
};

// Moving along one axis only encounters boxes whose other axis overlaps.
// The ends of the merged interval around the starting point are the nearest
// free positions. Touching intervals leave their common endpoint available.
function nearestFree(value, intervals) {
  intervals.sort((a, b) => a[0] - b[0]);
  for (let i = 0; i < intervals.length;) {
    let [start, end] = intervals[i++];
    while (i < intervals.length && intervals[i][0] < end) end = Math.max(end, intervals[i++][1]);
    if (start >= value) break;
    if (value < end) return value - start <= end - value ? start : end;
  }
  return value;
}

// Keep captions close to their arrows without covering cards or earlier labels.
// Moving along either axis gives a free position even in a dense component.
export function placeLabel(box, obstacles, gap = 8) {
  const horizontal = [], vertical = [];
  for (const other of obstacles) {
    if (box.y < other.y + other.height + gap && other.y < box.y + box.height + gap) {
      horizontal.push([other.x - box.width - gap, other.x + other.width + gap]);
    }
    if (box.x < other.x + other.width + gap && other.x < box.x + box.width + gap) {
      vertical.push([other.y - box.height - gap, other.y + other.height + gap]);
    }
  }
  const x = nearestFree(box.x, horizontal), y = nearestFree(box.y, vertical);
  return Math.abs(x - box.x) < Math.abs(y - box.y) ? { ...box, x } : { ...box, y };
}

function separate(box, placed) {
  const horizontal = [], vertical = [];
  let collides = false;
  for (const other of placed) {
    const left = other.x - box.width - GAP, right = other.x + other.width + GAP;
    const top = other.y - box.height - GAP, bottom = other.y + other.height + GAP;
    const inX = left < box.x && box.x < right, inY = top < box.y && box.y < bottom;
    if (inY) horizontal.push([left, right]);
    if (inX) vertical.push([top, bottom]);
    if (inX && inY) collides = true;
  }
  if (!collides) return;
  const x = nearestFree(box.x, horizontal), y = nearestFree(box.y, vertical);
  if (Math.abs(x - box.x) / 2 <= Math.abs(y - box.y)) box.x = x;
  else box.y = y;
}

function settle(members, links) {
  const points = members.map((node, index) => ({ ...node,
    x: Math.cos(index * 2.399963) * Math.sqrt(index) * 180,
    y: Math.sin(index * 2.399963) * Math.sqrt(index) * 180, vx: 0, vy: 0 }));
  const lookup = new Map(points.map(node => [node.id, node]));
  const springs = links.map(([a, b]) => [lookup.get(a), lookup.get(b)]);
  const iterations = Math.min(240, Math.max(60, Math.floor(24000 / points.length)));
  for (let step = 0; step < iterations; step++) {
    const alpha = 1 - step / iterations;
    for (const node of points) { node.fx = -node.x * .004; node.fy = -node.y * .004; }
    for (let i = 0; i < points.length; i++) for (let j = i + 1; j < points.length; j++) {
      const a = points[i], b = points[j];
      const dx = b.x - a.x || .01, dy = b.y - a.y || .01, length = Math.hypot(dx, dy);
      const repulsion = 90000 / Math.max(10000, length * length);
      let fx = dx / length * repulsion, fy = dy / length * repulsion;
      const xOverlap = (a.width + b.width) / 2 + GAP - Math.abs(dx);
      const yOverlap = (a.height + b.height) / 2 + GAP - Math.abs(dy);
      if (xOverlap > 0 && yOverlap > 0) {
        if (xOverlap < yOverlap) fx += Math.sign(dx) * xOverlap * .5;
        else fy += Math.sign(dy) * yOverlap * .5;
      }
      a.fx -= fx; a.fy -= fy; b.fx += fx; b.fy += fy;
    }
    for (const [a, b] of springs) {
      const dx = b.x - a.x || .01, dy = b.y - a.y || .01, length = Math.hypot(dx, dy);
      const radius = node => Math.min(node.width * length / (2 * Math.abs(dx)), node.height * length / (2 * Math.abs(dy)));
      const pull = (length - radius(a) - radius(b) - 140) * .045;
      const fx = dx / length * pull, fy = dy / length * pull;
      a.fx += fx; a.fy += fy; b.fx -= fx; b.fy -= fy;
    }
    for (const node of points) {
      node.vx = (node.vx + node.fx * alpha) * .65;
      node.vy = (node.vy + node.fy * alpha) * .65;
      node.x += Math.max(-35, Math.min(35, node.vx));
      node.y += Math.max(-35, Math.min(35, node.vy));
    }
  }
  // Wide cards tend to escape collisions vertically. Spread a tall component
  // across the landscape canvas before resolving its remaining collisions.
  const settled = extent(points.map(node => ({ ...node, x: node.x - node.width / 2, y: node.y - node.height / 2 })));
  const stretch = Math.max(1, Math.sqrt(1.7 * settled.height / settled.width));
  for (const node of points) { node.x *= stretch; node.y /= stretch; }
  // Keep settled neighbors fixed as each remaining collision is resolved.
  const placed = [];
  for (const point of points) {
    const box = { id: point.id, x: point.x - point.width / 2, y: point.y - point.height / 2, width: point.width, height: point.height };
    separate(box, placed);
    placed.push(box);
  }
  const bounds = extent(placed);
  for (const box of placed) { box.x -= bounds.x; box.y -= bounds.y; }
  return { boxes: placed, width: bounds.width, height: bounds.height };
}

export function forcePositions(subjects, edges) {
  const nodes = [...subjects].sort(byId), lookup = new Map(nodes.map(node => [node.id, node]));
  const neighbors = new Map(nodes.map(node => [node.id, new Set()]));
  const pairs = new Map();
  for (const { source, target } of edges) {
    if (source === target || !lookup.has(source) || !lookup.has(target)) continue;
    const pair = [source, target].sort(); pairs.set(JSON.stringify(pair), pair);
    neighbors.get(source).add(target); neighbors.get(target).add(source);
  }
  const pending = new Set(lookup.keys()), groups = [];
  for (const node of nodes) {
    if (!pending.delete(node.id)) continue;
    const component = new Set([node.id]);
    for (const id of component) for (const next of neighbors.get(id)) if (pending.delete(next)) component.add(next);
    groups.push(settle(nodes.filter(member => component.has(member.id)),
      [...pairs.values()].filter(([source]) => component.has(source)).sort((a, b) => JSON.stringify(a).localeCompare(JSON.stringify(b)))));
  }
  groups.sort((a, b) => b.boxes.length - a.boxes.length || byId(a.boxes[0], b.boxes[0]));
  if (!groups.length) return new Map();
  // Compare component packings for a landscape canvas. A fixed shelf width
  // can otherwise stack two large connected clusters into a very tall diagram.
  const pack = width => {
    const boxes = []; let x = 0, y = 0, rowHeight = 0;
    for (const group of groups) {
      if (x && x + group.width > width) { x = 0; y += rowHeight + 80; rowHeight = 0; }
      for (const box of group.boxes) boxes.push({ ...box, x: box.x + x, y: box.y + y });
      x += group.width + 80; rowHeight = Math.max(rowHeight, group.height);
    }
    const bounds = extent(boxes);
    return { boxes, score: Math.max(bounds.width / 1.7, bounds.height) };
  };
  let width = 0, best;
  for (const group of groups) {
    width += group.width + 80;
    const candidate = pack(width - 80);
    if (!best || candidate.score < best.score) best = candidate;
  }
  return new Map(best.boxes.map(box => [box.id, box]));
}

export function forceRoutes(edges, boxes) {
  const pairs = new Map(), routes = new Map();
  for (const edge of edges) {
    const key = JSON.stringify([edge.source, edge.target].sort());
    if (!pairs.has(key)) pairs.set(key, []);
    pairs.get(key).push(edge);
  }
  for (const members of pairs.values()) members.sort(byId).forEach((edge, index) => {
    const source = boxes.get(edge.source), target = boxes.get(edge.target);
    routes.set(edge.id, { type: 'force', offset: (index - (members.length - 1) / 2) * 36,
      reverse: edge.source > edge.target, lane: index,
      outer: Math.max(boxes.get(source.facet)?.x + boxes.get(source.facet)?.width || 0, source.x + source.width, target.x + target.width) + 48 + index * 24 });
  });
  return routes;
}

export function forceGeometry(source, target, route) {
  if (source === target || source.facet && source.facet === target.facet) {
    const sy = source.y + 24, ty = target.y + (source === target ? target.height - 18 : 24);
    return { path: `M${source.x + source.width},${sy} C${route.outer},${sy} ${route.outer},${ty} ${target.x + target.width},${ty}`,
      x: route.outer, y: (sy + ty) / 2, labelAnchor: 'start',
      bounds: { x: route.outer, y: Math.min(sy, ty), width: 16, height: Math.abs(sy - ty) } };
  }
  const a = { x: source.x + source.width / 2, y: source.y + source.height / 2 };
  const b = { x: target.x + target.width / 2, y: target.y + target.height / 2 };
  const dx = b.x - a.x, dy = b.y - a.y, length = Math.hypot(dx, dy) || 1;
  const offset = route.offset * (route.reverse ? -1 : 1);
  const control = { x: (a.x + b.x) / 2 - dy / length * offset, y: (a.y + b.y) / 2 + dx / length * offset };
  const boundary = (center, box) => {
    const x = control.x - center.x, y = control.y - center.y;
    const scale = Math.min(box.width / (2 * Math.abs(x) || 1), box.height / (2 * Math.abs(y) || 1));
    return { x: center.x + x * scale, y: center.y + y * scale };
  };
  const start = boundary(a, source), end = boundary(b, target);
  return { path: `M${start.x},${start.y} Q${control.x},${control.y} ${end.x},${end.y}`,
    x: (start.x + 2 * control.x + end.x) / 4, y: (start.y + 2 * control.y + end.y) / 4 - 8,
    bounds: extent([start, end, control].map(point => ({ ...point, width: 1, height: 1 }))) };
}
