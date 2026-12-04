// Captured corpus ownership stays separate from the map's facet-kind grouping.
import { guidedViewAvailability, MAP_VIEWS } from './view-definitions.mjs';
import { READING_STEPS, stepFor } from './reading-steps.mjs';
import { indexClassifications } from './classification-filters.mjs';

export function createScene(saved = {}) {
  const scene = { expanded: [], selected: null, focus: null,
    hiddenPerspectives: [], viewBox: null,
    childBrowsers: {}, revealedPaths: [], connectionRoot: null, connectionViewBox: null,
    designView: 'explore', designOptions: {}, designViewBox: null, designStates: {}, explorationMode: 'split', explorationSelection: null,
    mapMode: 'split', splitRatio: 40, controlsOpen: true, inspectorOpen: true, ...saved, nodes: {}, claims: {}, discovery: {}, childrenByOwner: {}, facetsByPerspective: {} };
  scene.modeler = null; // Captured provenance, never restored from browser preferences.
  scene.evidence = new Map();
  scene.viewAvailability = guidedViewAvailability(null, []);
  if (!Object.hasOwn(MAP_VIEWS, scene.designView)) scene.designView = 'explore';
  scene.readingSteps = Object.fromEntries(Object.keys(READING_STEPS).map(mode =>
    [mode, stepFor(mode, saved.readingSteps?.[mode] || (mode === 'domain' ? saved.domainStep : null)).id]));
  delete scene.domainStep;
  scene.mapMode = scene.mapMode === 'focus' ? 'focus' : 'split';
  scene.splitRatio = Number.isFinite(scene.splitRatio) ? Math.max(0, Math.min(100, scene.splitRatio)) : 40;
  delete scene.trail;
  delete scene.connectionExpanded;
  delete scene.designExpanded;
  delete scene.showRootAspectClaims;
  if ((scene.designView === 'explore' ? scene.mapMode : scene.explorationMode) === 'focus') scene.splitRatio = 0;
  if (scene.selected?.type === 'edge' && scene.selected.viewport !== 'connections') scene.selected = null;
  delete scene.positions; // Saved anchors from the former column layout are obsolete.
  delete scene.predicates; // Retired filters must not hide connections on return.
  delete scene.explorationPredicates;
  delete scene.pinned;
  // The former low-level view was scoped to a subsystem. Its viewport and
  // detail options cannot describe the new full four-Perspective inventory.
  if (scene.designView === 'low-level' && 'designScope' in saved) {
    scene.designOptions = {}; scene.designViewBox = null;
  }
  delete scene.designScope;
  const restoreDesign = (state, mode) => {
    const restored = { ...state, options: { ...state.options } };
    delete restored.expanded;
    delete restored.options.summaries;
    if (restored.selected?.type === 'edge' && restored.selected.id?.startsWith?.('["interface-summary",')) {
      restored.selected = null;
    }
    if (restored.options.layout === 'rows') restored.viewBox = null;
    delete restored.options.layout; delete restored.predicates;
    // Preserve the oldest high-level detail toggles as explicit kind choices.
    const options = restored.options;
    if (mode === 'high-level' && !Array.isArray(options.facetKinds) && (options.domain || options.runtime || options.interfaces)) {
      options.facetKinds = ['domain:purpose-and-scope', 'domain:required-capabilities', 'architecture:system-context', 'architecture:architectural-participants',
        ...(options.domain ? ['domain:domain-participants', 'domain:domain-concepts', 'domain:intentions', 'domain:domain-rules'] : []),
        ...(options.runtime ? ['architecture:runtime-units'] : []),
        ...(options.interfaces ? ['subsystem-interfaces:interfaces', 'subsystem-interfaces:exchanges'] : [])];
    }
    delete options.domain; delete options.runtime; delete options.interfaces;
    // Former view defaults have different contents. Fit the first reading step,
    // retaining explicit filters and options as that step's customization.
    const hadSteps = saved.readingSteps?.[mode] || mode === 'domain' && saved.domainStep;
    if (!hadSteps && READING_STEPS[mode] && !Array.isArray(options.facetKinds)) {
      restored.viewBox = null; restored.selected = null;
    }
    return restored;
  };
  const active = restoreDesign({ options: scene.designOptions, viewBox: scene.designViewBox,
    selected: scene.selected }, scene.designView);
  scene.designOptions = active.options; scene.designViewBox = active.viewBox;
  scene.selected = active.selected;
  if (!scene.selected) scene.focus = null;
  scene.designStates = Object.fromEntries(Object.entries(scene.designStates).flatMap(([key, state]) => {
    const [mode, ...suffix] = key.split(':');
    const id = suffix.join(':');
    // Old low-level suffixes identify subsystem scopes, even if a scope happens
    // to share a name with one of the new reading steps.
    if (mode === 'low-level' && id && !saved.readingSteps?.[mode]) return [];
    if (MAP_VIEWS[mode]?.defaultKinds && !id) return [[mode, restoreDesign(state, mode)]];
    if (!READING_STEPS[mode] || id && !READING_STEPS[mode].some(step => step.id === id)) return [];
    return [[`${mode}:${stepFor(mode, id).id}`, restoreDesign(state, mode)]];
  }));
  return scene;
}

export function groupId(perspective, kind) { return JSON.stringify(['facet-kind', perspective, kind]); }

export function ingest(scene, payload) {
  if (payload.provenance) scene.modeler = payload.provenance.modeler || null;
  for (const item of payload.evidence || []) scene.evidence.set(item.reference.id, item);
  for (const diagnostic of payload.evidence_diagnostics || []) {
    if (diagnostic.subject && !scene.evidence.has(diagnostic.subject)) scene.evidence.set(diagnostic.subject, { diagnostic });
  }
  for (const node of payload.nodes) scene.nodes[node.id] = node;
  for (const scope of payload.discovery || []) scene.discovery[scope.perspective] = scope;
  if (payload.predicate_labels) scene.predicateLabels = payload.predicate_labels;
  for (const [definitionOrder, kind] of (payload.facet_kinds || []).entries()) {
    const id = groupId(kind.perspective, kind.id);
    scene.nodes[id] = { id, label: kind.label, node_kind: 'facet-kind', owner: kind.perspective,
      facet_kind: kind.id, definitionOrder, aspect_kinds: kind.aspects, source_location: kind.source_location,
      href: scene.nodes[kind.perspective]?.href };
  }
  // Keep discovered instances navigable if their definition could not be loaded.
  for (const node of payload.nodes.filter(n => n.node_kind === 'facet')) {
    const id = groupId(node.owner, node.facet_kind);
    scene.nodes[id] ||= { id, label: node.facet_kind.split(':').at(-1).replaceAll('-', ' '),
      node_kind: 'facet-kind', facet_kind: node.facet_kind, owner: node.owner,
      aspect_kinds: null, href: scene.nodes[node.owner]?.href };
  }
  for (const claim of payload.claims || []) scene.claims[claim.id] = claim;
  for (const record of payload.result?.records || []) {
    if (record.category === 'relationship-claim') scene.claims[record.claim.id] = record.claim;
  }
  // Rebuild once after ingestion. Disclosure, selection, and search reuse these
  // complete lists without scanning the corpus for every displayed container.
  scene.childrenByOwner = {}; scene.facetsByPerspective = {};
  const perspectives = [];
  for (const node of Object.values(scene.nodes)) {
    const owner = node.node_kind === 'facet' ? groupId(node.owner, node.facet_kind) : node.owner;
    if (owner) (scene.childrenByOwner[owner] ||= []).push(node);
    if (node.node_kind === 'facet') (scene.facetsByPerspective[node.owner] ||= []).push(node);
    if (node.node_kind === 'perspective') perspectives.push(node);
  }
  scene.classificationIndex = indexClassifications(scene);
  scene.interfaceProviders = new Map();
  scene.internalClaimsByFacet = new Map();
  for (const claim of Object.values(scene.claims)) {
    const facet = facetFor(scene, claim.source);
    const target = facetFor(scene, claim.target);
    if (claim.predicate === 'subsystem-interfaces:binds-provider' && facet && target) {
      if (!scene.interfaceProviders.has(facet.id)) scene.interfaceProviders.set(facet.id, []);
      scene.interfaceProviders.get(facet.id).push(target.id);
    }
    if (!facet || facet !== target || claim.source === facet.id && claim.target === facet.id) continue;
    if (!scene.internalClaimsByFacet.has(facet.id)) scene.internalClaimsByFacet.set(facet.id, []);
    scene.internalClaimsByFacet.get(facet.id).push(claim);
  }
  scene.expanded = scene.expanded.filter(id => isMapGroup(scene.nodes[id]));
  scene.viewAvailability = guidedViewAvailability(scene.modeler, perspectives);
}

export function ancestors(scene, id, display = false) {
  const result = [];
  let node = scene.nodes[id];
  while (node?.owner) {
    const owner = display && node.node_kind === 'facet' ? groupId(node.owner, node.facet_kind) : node.owner;
    if (result.includes(owner)) break;
    result.push(owner); node = scene.nodes[owner];
  }
  return result;
}

export function perspectiveOf(scene, id) {
  return [id, ...ancestors(scene, id)].find(key => scene.nodes[key]?.node_kind === 'perspective');
}

export function facetFor(scene, id) {
  const node = scene.nodes[id];
  if (node?.node_kind === 'facet') return node;
  return node?.node_kind === 'aspect' ? scene.nodes[node.owner] : null;
}

export function children(scene, id) {
  return scene.childrenByOwner[id] || [];
}

export function isMapGroup(node) {
  return node?.node_kind === 'perspective' || node?.node_kind === 'facet-kind';
}

export function expandToFacets(scene) {
  scene.expanded = Object.values(scene.nodes)
    .filter(isMapGroup).map(node => node.id);
}

export function visibleNodes(scene) {
  const expanded = new Set(scene.expanded);
  return Object.values(scene.nodes).filter(node => node.node_kind !== 'aspect' && !scene.hiddenPerspectives.includes(perspectiveOf(scene, node.id))
    && ancestors(scene, node.id, true).every(id => expanded.has(id)));
}

export function reveal(scene, id) {
  if (!scene.nodes[id]) return false;
  scene.expanded = [...new Set([...scene.expanded, ...ancestors(scene, id, true).filter(owner => isMapGroup(scene.nodes[owner]))])];
  scene.hiddenPerspectives = scene.hiddenPerspectives.filter(key => key !== perspectiveOf(scene, id));
  return true;
}

export function selectNode(scene, id, { viewport } = {}) {
  scene.selected = { type: 'node', id };
  if (viewport === 'connections') scene.selected.viewport = viewport;
}

export function collapse(scene, id) { scene.expanded = scene.expanded.filter(key => key !== id); }
export function expand(scene, id) {
  if (isMapGroup(scene.nodes[id])) scene.expanded = [...new Set([...scene.expanded, id])];
}
export function showPerspectives(scene, ids) {
  scene.hiddenPerspectives = scene.hiddenPerspectives.filter(id => !ids.includes(id)); return true;
}
export function aspectSummary(scene, id) {
  const node = scene.nodes[id];
  const aspects = children(scene, id);
  const definitions = scene.nodes[groupId(node.owner, node.facet_kind)]?.aspect_kinds;
  const present = new Set(aspects.map(n => n.aspect_kind));
  return { discovered: aspects.length, possible: definitions?.length ?? null,
    complete: Boolean(scene.discovery[node.owner]?.inventory_complete),
    missing: definitions?.filter(kind => !present.has(kind.id)) ?? [] };
}

export function discoveryLabel(scene, node) {
  const complete = scene.discovery[perspectiveOf(scene, node.id)]?.inventory_complete;
  if (node.node_kind === 'facet') {
    const counts = aspectSummary(scene, node.id);
    return complete && counts.possible === counts.discovered ? 'Sections loaded' : `${complete ? '' : 'At least '}${counts.discovered} of ${counts.possible ?? '?'} sections loaded`;
  }
  const facets = node.node_kind === 'facet-kind' ? children(scene, node.id) : scene.facetsByPerspective[node.id] || [];
  return `${complete ? '' : 'At least '}${facets.length} topic${facets.length === 1 ? '' : 's'} loaded`;
}

export function projectEdges(scene) {
  const visible = new Set(visibleNodes(scene).map(n => n.id));
  // Project each claim to its nearest visible display ancestor, including
  // collapsed kind groups. These are navigation summaries, not new claims.
  // Claims never attach to Perspective frames.
  const endpoint = id => [id, ...ancestors(scene, id, true)].find(key => visible.has(key)
    && ['facet-kind', 'facet'].includes(scene.nodes[key]?.node_kind));
  const groups = new Map();
  for (const claim of Object.values(scene.claims)) {
    const source = endpoint(claim.source), target = endpoint(claim.target);
    if (!source || !target) continue;
    const derived = source !== claim.source || target !== claim.target;
    // A relationship within one card cannot describe a path to another card.
    if (derived && source === target) continue;
    const key = JSON.stringify([source, target, claim.predicate, derived]);
    const edge = groups.get(key) || { id: key, source, target, predicate: claim.predicate,
      category: derived ? 'summary' : 'claim', claims: [] };
    edge.label = scene.predicateLabels?.[claim.predicate];
    if (!edge.label && claim.predicate === MAP_VIEWS.domain.conceptDependency.predicate) {
      edge.label = MAP_VIEWS.domain.conceptDependency.label;
    }
    edge.claims.push(claim); groups.set(key, edge);
  }
  return [...groups.values()];
}

export function summaryLabel(scene, edge) {
  const aspects = edge.claims.every(c => [c.source, c.target].some(id => scene.nodes[id]?.node_kind === 'aspect'));
  return `Derived from ${edge.claims.length} ${aspects ? 'section ' : ''}relationship${edge.claims.length === 1 ? '' : 's'}`;
}

// Kind names need their Perspective outside the canvas frame. Other endpoints
// need it when the two sides cross Perspectives; Aspects also name their Facet.
export function subjectLabel(scene, id, peerId = null) {
  const node = scene.nodes[id];
  const facet = node?.node_kind === 'aspect' && scene.nodes[node.owner];
  const label = facet ? `${facet.label} · ${node.label}` : node?.label || id;
  const perspective = perspectiveOf(scene, id);
  const qualify = node?.node_kind === 'facet-kind' || (peerId && perspective !== perspectiveOf(scene, peerId));
  return qualify && perspective && node.node_kind !== 'perspective'
    ? `${scene.nodes[perspective].label} · ${label}` : label;
}

export function filterChildren(nodes, { search = '' } = {}) {
  return nodes.filter(node => `${node.label} ${node.facet_kind || node.aspect_kind || ''} ${node.id}`
    .toLowerCase().includes(search.toLowerCase()));
}
