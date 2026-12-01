// Guided views place facet cards by the claims that connect them.
import { projectEdges } from './model.mjs';
import { boundsFor } from './layout.mjs';
import { forcePositions, forceRoutes } from './force-layout.mjs';

const WIDTH = 360;
export const DESIGN_HEADER_HEIGHT = 84;

export function layoutDesign(scene, selection) {
  const boxes = new Map();
  const facets = Object.values(scene.nodes).filter(n => n.node_kind === 'facet' && selection.facets.has(n.id));
  const edges = projectEdges(scene);
  const positions = forcePositions(facets.map(facet => ({ id: facet.id, width: WIDTH, height: DESIGN_HEADER_HEIGHT })), edges);
  for (const facet of facets) boxes.set(facet.id, { ...positions.get(facet.id), facet: facet.id });
  return { boxes, frames: [], nodes: facets, edges, routes: forceRoutes(edges, boxes), bounds: boundsFor([...boxes.values()]), guided: true, force: true };
}
