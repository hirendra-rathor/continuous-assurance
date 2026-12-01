// Compute facet focus from original claims, independently of collapsed display groups.
import { ancestors, children, facetFor } from './model.mjs';
import { comparePerspectives } from './layout.mjs';

export function facetReachability(scene, selectedId, order = []) {
  if (scene.nodes[selectedId]?.node_kind !== 'facet') return null;
  const adjacency = new Map();
  const connect = (source, target, claim, direction) => {
    if (!adjacency.has(source)) adjacency.set(source, []);
    adjacency.get(source).push({ target, claim, direction });
  };
  for (const claim of Object.values(scene.claims)) {
    const source = facetFor(scene, claim.source), target = facetFor(scene, claim.target);
    if (source?.node_kind !== 'facet' || target?.node_kind !== 'facet') continue;
    // Only the selected facet may introduce a step within one Perspective.
    if (source.owner === target.owner && source.id !== selectedId && target.id !== selectedId) continue;
    const sourcePerspective = scene.nodes[source.owner], targetPerspective = scene.nodes[target.owner];
    if (!sourcePerspective || !targetPerspective) continue;
    // Reading order determines navigation; the claim's authored arrow is unchanged.
    const direction = Math.sign(comparePerspectives(targetPerspective, sourcePerspective, order));
    connect(source.id, target.id, claim.id, direction);
    connect(target.id, source.id, claim.id, -direction);
  }
  const facets = new Set([selectedId]), claims = new Set();
  // Each predecessor moves toward the root in the traversal's reading order.
  // Multiple original claims between the same facets share a navigation step.
  const predecessors = new Map();
  const recordStep = (from, to) => {
    if (from === to) return;
    if (!predecessors.has(to)) predecessors.set(to, new Set());
    predecessors.get(to).add(from);
  };
  for (const connection of adjacency.get(selectedId) || []) {
    if (connection.direction !== 0) continue;
    claims.add(connection.claim);
    facets.add(connection.target);
    recordStep(selectedId, connection.target);
  }
  const roots = [...facets];
  // Start both walks at the selection and its direct local neighbors. A reached
  // upstream facet cannot seed a downstream walk, or vice versa.
  for (const direction of [-1, 1]) {
    const visited = new Set(roots), queue = [...roots];
    for (let index = 0; index < queue.length; index++) {
      for (const connection of adjacency.get(queue[index]) || []) {
        if (connection.direction !== direction) continue;
        claims.add(connection.claim);
        facets.add(connection.target);
        recordStep(queue[index], connection.target);
        if (visited.has(connection.target)) continue;
        visited.add(connection.target);
        queue.push(connection.target);
      }
    }
  }
  // Keep owners and original Aspect endpoints addressable for inspection.
  const nodes = new Set(facets);
  for (const id of facets) for (const owner of ancestors(scene, id, true)) nodes.add(owner);
  for (const id of facets) for (const aspect of children(scene, id)) nodes.add(aspect.id);
  return { facets, claims, nodes, predecessors };
}

// Keep each emphasized facet and the revealed links leading into it. Removing
// one facet cuts only its incident links, so previous selections can stand alone.
export function toggleFacetPaths(revealed, root, target, predecessors) {
  if (target !== root && !predecessors.has(target)) return revealed;
  const paths = new Map(revealed.map(([id, parents]) => [id, new Set(parents)]));
  const revealLink = (id, parent) => {
    if (!paths.has(id)) paths.set(id, new Set());
    paths.get(id).add(parent);
  };
  if (target === root) {
    for (const [id, parents] of predecessors) {
      if (parents.has(root)) revealLink(id, root);
    }
  } else if (paths.delete(target)) {
    for (const parents of paths.values()) parents.delete(target);
  } else {
    const targets = new Set([target]);
    const direct = predecessors.get(target).has(root);
    for (const id of targets) {
      const parents = direct ? [root] : predecessors.get(id);
      for (const parent of parents) {
        revealLink(id, parent);
        if (parent !== root) targets.add(parent);
      }
    }
  }
  return [...paths].map(([id, parents]) => [id, [...parents]]);
}
