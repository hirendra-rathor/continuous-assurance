// Draw the reachable facets in Perspective bands. Only original claims on
// qualifying paths contribute to their arrows.
import { projectEdges, isMapGroup } from './model.mjs';
import { boundsFor, comparePerspectives } from './layout.mjs';
import { forceRoutes } from './force-layout.mjs';

export function connectionScene(scene, reachability) {
  return { ...scene, hiddenPerspectives: [],
    expanded: Object.values(scene.nodes).filter(isMapGroup).map(node => node.id),
    claims: Object.fromEntries(Object.entries(scene.claims).filter(([id]) => reachability?.claims.has(id))),
  };
}

export function revealedEdges(layout, revealedPaths) {
  const paths = new Map(revealedPaths.map(([id, parents]) => [id, new Set(parents)]));
  return layout.edges.filter(({ source, target }) => paths.get(target)?.has(source) || paths.get(source)?.has(target));
}

export function layoutConnections(scene, order, reachability) {
  const boxes = new Map(), frames = [], nodes = [];
  const edges = reachability ? projectEdges(scene) : [];
  if (reachability) {
    const perspectives = Object.values(scene.nodes).filter(node => node.node_kind === 'perspective')
      .sort((a, b) => comparePerspectives(a, b, order));
    const rows = perspectives.map(node => (scene.facetsByPerspective[node.id] || []).filter(facet => reachability.facets.has(facet.id)));
    const width = 220 + Math.max(1, ...rows.map(row => row.length)) * 420;
    perspectives.forEach((perspective, band) => {
      const y = band * 200;
      const frame = { id: perspective.id, x: 0, y, width, height: 102, band, count: rows[band].length };
      nodes.push(perspective); frames.push(frame); boxes.set(perspective.id, frame);
      rows[band].forEach((facet, index) => {
        nodes.push(facet);
        boxes.set(facet.id, { x: 220 + index * 420, y: y + 18, width: 340, height: 66, band, facet: facet.id });
      });
    });
  }
  const routes = forceRoutes(edges, boxes);
  // A shallow bend separates long arrows from collinear shorter ones. The
  // route stays near its endpoints, even when it crosses intervening cards.
  for (const edge of edges) {
    const source = boxes.get(edge.source), target = boxes.get(edge.target);
    const bandDistance = Math.abs(source.band - target.band);
    const span = bandDistance || Math.abs(source.x - target.x) / 420;
    if (span > 1) routes.get(edge.id).offset += Math.min(96, span * 20);
  }
  return { boxes, frames, nodes, edges, routes, bounds: boundsFor([...boxes.values()]) };
}
