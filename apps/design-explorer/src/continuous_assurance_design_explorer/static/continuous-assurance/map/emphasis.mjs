// Reuse the incoming and outgoing arrows while the reader inspects one layout.
const indexes = new WeakMap();

function indexLayout(layout) {
  if (indexes.has(layout)) return indexes.get(layout);
  const index = new Map([...layout.boxes.keys()].map(id => [id, { incoming: [], outgoing: [] }]));
  for (const arrow of layout.edges) {
    index.get(arrow.source).outgoing.push(arrow);
    index.get(arrow.target).incoming.push(arrow);
  }
  indexes.set(layout, index);
  return index;
}

export function selectionEmphasis(layout, selected) {
  if (!layout?.guided || selected?.type !== 'node' || !layout.boxes.has(selected.id)) return null;
  const index = indexLayout(layout);
  const nodes = new Set([selected.id]), edges = new Set();
  // Trace each direction separately. Two facets pointing to the same target
  // do not form a path from one source to the other.
  for (const [direction, next] of [['outgoing', 'target'], ['incoming', 'source']]) {
    const reached = new Set([selected.id]);
    for (const id of reached) {
      for (const arrow of index.get(id)[direction]) {
        edges.add(arrow.id);
        nodes.add(arrow[next]);
        reached.add(arrow[next]);
      }
    }
  }
  return { nodes, edges };
}
