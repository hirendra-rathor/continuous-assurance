// Guided views select captured subjects and claims under their supported Compact releases.
import { ancestors, children, facetFor, groupId } from './model.mjs';
import { MAP_VIEWS, supportsAreaRelease } from './view-definitions.mjs';
import { READING_STEPS, readingStep } from './reading-steps.mjs';
import { classificationSelection } from './classification-filters.mjs';

export const PARTICIPANT = 'architecture:architectural-participants';

export function designKindChoices(scene, mode = scene.designView) {
  const choices = new Map();
  const { areas = [], includeEmptyKinds, excludedKinds = [] } = MAP_VIEWS[mode] || {};
  for (const node of Object.values(scene.nodes)) {
    const owner = scene.nodes[node.owner];
    const includeEmptyKind = includeEmptyKinds && node.node_kind === 'facet-kind';
    if ((!includeEmptyKind && node.node_kind !== 'facet') || !areas.includes(owner?.area_id)) continue;
    if (excludedKinds.includes(node.facet_kind)) continue;
    if (!choices.has(node.facet_kind)) choices.set(node.facet_kind, {
      id: node.facet_kind, perspective: owner,
      label: scene.nodes[groupId(node.owner, node.facet_kind)]?.label || node.facet_kind.split(':').at(-1).replaceAll('-', ' '), count: 0,
    });
    if (node.node_kind === 'facet') choices.get(node.facet_kind).count++;
  }
  const result = [...choices.values()];
  if (includeEmptyKinds) {
    const rank = kind => scene.nodes[groupId(kind.perspective.id, kind.id)]?.definitionOrder ?? Infinity;
    result.sort((a, b) => rank(a) - rank(b) || a.id.localeCompare(b.id));
  }
  return result;
}

export function designKinds(scene, mode = scene.designView) {
  const options = scene.designOptions || {};
  if (Array.isArray(options.facetKinds)) return new Set(options.facetKinds);
  const step = readingStep(scene, mode);
  if (step) return new Set(step.kinds);
  const defaults = MAP_VIEWS[mode]?.defaultKinds || [];
  return new Set(designKindChoices(scene, mode).map(kind => kind.id).filter(id => defaults.includes(id)));
}

export function designKindsForSubject(scene, id) {
  const mode = scene.designView, facet = facetFor(scene, id);
  if (!MAP_VIEWS[mode]?.targetClaims || scene.viewAvailability[mode] || !facet
    || !designKindChoices(scene).some(kind => kind.id === facet.facet_kind)) return null;
  // Opening a target reveals its kind without discarding the reader's other choices.
  const kinds = new Set([...designKinds(scene), facet.facet_kind]);
  return classificationSelection(scene, mode, undefined, kinds).includesFacet(facet) ? kinds : null;
}

export function readingStepForSubject(scene, id) {
  const mode = scene.designView, facet = facetFor(scene, id), steps = READING_STEPS[mode];
  if (!steps || scene.viewAvailability[mode] || !facet
    || !designKindChoices(scene).some(kind => kind.id === facet.facet_kind)) return null;
  const current = readingStep(scene);
  const visible = (candidate, step) => {
    const kinds = designKinds(candidate);
    return kinds.has(facet.facet_kind) && classificationSelection(candidate, mode, step.id, kinds).includesFacet(facet);
  };
  if (visible(scene, current)) return current;
  // An explicit subject link may choose another step, but cannot reset any
  // step's saved filters or re-enable a kind the reader hid in the current one.
  return steps.find(step => step.id !== current.id && visible({ ...scene,
    readingSteps: { ...scene.readingSteps, [mode]: step.id },
    designOptions: scene.designStates[`${mode}:${step.id}`]?.options || {},
  }, step)) || null;
}

export function offeredCapabilityRelation(scene) {
  const current = Object.values(scene.nodes).some(n => n.node_kind === 'perspective'
    && n.area_id === 'area:subsystem-design' && n.version !== '0.1.0' && supportsAreaRelease(n));
  return current ? { predicate: 'subsystem-design:offers-capability', component: 'source', capability: 'target' }
    : { predicate: 'subsystem-design:offered-by-component', component: 'target', capability: 'source' };
}

export function designSelection(scene, mode = scene.designView) {
  const definition = MAP_VIEWS[mode];
  if (!definition?.areas || scene.viewAvailability[mode]) return null;
  const choices = designKindChoices(scene, mode), kinds = designKinds(scene, mode);
  const allowed = new Set(choices.filter(choice => kinds.has(choice.id)).map(choice => choice.id));
  const classifications = classificationSelection(scene, mode, readingStep(scene, mode)?.id, kinds);
  const facets = new Set(Object.values(scene.nodes).filter(n => n.node_kind === 'facet'
    && allowed.has(n.facet_kind) && classifications.includesFacet(n)).map(n => n.id));
  const claims = new Set();
  const testTargets = new Map();
  const { targetClaims } = definition;
  const targetKinds = targetClaims ? new Set(choices.filter(kind =>
    targetClaims.targetAreas.includes(kind.perspective.area_id)).map(kind => kind.id)) : null;
  for (const claim of Object.values(scene.claims)) {
    const source = facetFor(scene, claim.source), target = facetFor(scene, claim.target);
    if (!source || !target) continue;
    if (targetKinds) {
      if (claim.predicate !== targetClaims.predicate || !targetClaims.sourceKinds.includes(source.facet_kind) || !targetKinds.has(target.facet_kind)) continue;
      if (!testTargets.has(source.id)) testTargets.set(source.id, new Set());
      testTargets.get(source.id).add(target.id);
    }
    if (facets.has(source.id) && facets.has(target.id)) claims.add(claim.id);
  }
  const nodes = new Set(facets);
  for (const id of facets) {
    for (const owner of ancestors(scene, id, true)) nodes.add(owner);
    for (const aspect of children(scene, id)) nodes.add(aspect.id);
  }
  return { facets, claims, nodes, mode, choices, kinds, testTargets, kindPalette: definition.kindPalette,
    classificationsCustomized: classifications.customized, providerFilterActive: classifications.providerFilterActive,
    selectedKindCount: choices.reduce((count, kind) => count + (kinds.has(kind.id) ? kind.count : 0), 0),
    available: choices.reduce((count, kind) => count + kind.count, 0) };
}
