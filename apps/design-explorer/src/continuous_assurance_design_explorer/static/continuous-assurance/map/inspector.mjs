import { element as el, button } from '../dom.mjs';
import { nodeKindLabel } from '../labels.mjs';
import { referencedBy } from '../views/references.mjs';
import { facetArticle } from '../views/inline-facet.mjs';
import { sourceReference } from '../views/evidence.mjs';
import { ancestors, children, filterChildren, perspectiveOf, aspectSummary, discoveryLabel, summaryLabel, subjectLabel } from './model.mjs';
import { MAP_VIEWS } from './view-definitions.mjs';
import { captureFocus, restoreFocus } from './focus.mjs';

export function action(text, callback, options = {}) {
  const control = button(text, { className: 'map-action', ...options, dataset: { mapFocus: text, ...options.dataset } });
  control.addEventListener('click', callback); return control;
}
const p = text => el('p', { text });
const CLAIMS_PER_PAGE = 25;

export function sourceDisclosure(node, provenance) {
  const location = node.source_location || node.location;
  return el('details', { className: 'map-source' }, el('summary', { text: 'Source & graph details' }),
    location ? el('code', { text: `${location.repository} · ${location.path}:${location.span.start.line}` }) : null,
    ...provenance.repositories.map(repo => p(`${repo.id} · ${repo.revision || 'Captured tooling resource'}`)));
}

function qualification(scene, node) {
  const scope = scene.discovery[perspectiveOf(scene, node.id)];
  if (!scope) return p('Discovery status is unavailable.');
  const details = el('div', { className: 'map-qualification' },
    p(scope.inventory_complete ? 'All recorded topics and sections in this perspective are loaded.' : 'Inventory discovery is incomplete; counts are lower bounds.'),
    p(scope.relationships_complete ? 'All recorded connections available to this view are loaded.' : 'Relationship discovery is incomplete.'),
    scope.definitions_complete ? null : p('Kind definitions are unavailable; possible section counts are unknown.'),
    ...scope.limit_reasons.map(reason => p(`Query limit: ${reason}`)),
    ...scope.diagnostics.map(d => p(`${d.code}: ${d.message}`)),
    ...scope.unavailable_perspectives.map(id => p(`Unavailable perspective: ${id}`)));
  // Successful acquisition is secondary; missing data must remain visible.
  if (!scope.inventory_complete || !scope.relationships_complete || !scope.definitions_complete
      || scope.limit_reasons.length || scope.diagnostics.length || scope.unavailable_perspectives.length) return details;
  return el('details', { className: 'map-source' }, el('summary', { text: 'Loaded graph details' }), details);
}

function claimEvidence(scene, ids) {
  if (!ids.length) return p('No evidence references on this claim.');
  const local = ids.map(id => scene.evidence.get(id)?.reference).filter(ref => ref?.source === 'local-files');
  return el('details', {}, el('summary', { text: `Source evidence (${ids.length})` }),
    el('ul', {}, ...ids.map(id => {
      const item = scene.evidence.get(id);
      const ref = item?.reference;
      if (!ref) return el('li', {}, el('code', { text: id }), ' · ', item?.diagnostic?.message || 'Source unavailable in this snapshot.');
      return el('li', {}, item.href ? el('a', { href: item.href, text: ref.title }) : el('strong', { text: ref.title }),
        sourceReference(ref, local), !item.href && ref.uri ? el('code', { text: ref.uri }) : null);
    })));
}

function claimCard(view, claim) {
  const { scene } = view;
  return el('article', { className: 'map-claim', dataset: { focusScope: claim.id } },
    el('div', { className: 'map-kicker', text: 'Recorded relationship' }),
    action(subjectLabel(scene, claim.source, claim.target), () => view.show(claim.source, { inspectOnly: true }), { dataset: { mapFocus: 'source' } }),
    el('p', { className: 'map-predicate', text: `→ ${scene.predicateLabels?.[claim.predicate] || claim.predicate} →`, attrs: { title: claim.predicate } }),
    action(subjectLabel(scene, claim.target, claim.source), () => view.show(claim.target, { inspectOnly: true }), { dataset: { mapFocus: 'target' } }),
    p(claim.context || 'No claim context was supplied.'),
    claim.conditions?.length ? el('details', {}, el('summary', { text: 'Claim conditions' }),
      el('pre', {}, el('code', { text: JSON.stringify(claim.conditions, null, 2) }))) : null,
    claimEvidence(scene, claim.evidence || []),
    sourceDisclosure(claim, view.payload.provenance));
}

function renderClaims(view, claims, container = view.inspector) {
  const state = view.claimBrowser;
  state.start = Math.floor(Math.min(state.start, Math.max(0, claims.length - 1)) / CLAIMS_PER_PAGE) * CLAIMS_PER_PAGE;
  if (!claims.length) return;
  const region = el('section', { className: 'map-claims', attrs: { 'aria-label': 'Relationship claims' } });
  const list = el('div');
  const status = el('p', { className: 'map-claim-range', attrs: { 'aria-live': 'polite' } });
  const previous = action('Previous claims', () => { state.start -= CLAIMS_PER_PAGE; renderPage(); }, { dataset: { mapFocus: 'claims-previous' } });
  const next = action('Next claims', () => { state.start += CLAIMS_PER_PAGE; renderPage(); }, { dataset: { mapFocus: 'claims-next' } });
  const paged = claims.length > CLAIMS_PER_PAGE;
  if (paged) region.append(status, el('nav', { className: 'map-actions map-claim-pages', attrs: { 'aria-label': 'Relationship claim pages' } }, previous, next));
  region.append(list); container.append(region);
  function renderPage() {
    // Redraw only this page when browsing; later map redraws reuse its offset.
    const focused = region.ownerDocument.activeElement;
    const end = Math.min(state.start + CLAIMS_PER_PAGE, claims.length);
    list.replaceChildren(...claims.slice(state.start, end).map(claim => claimCard(view, claim)));
    status.textContent = `Claims ${state.start + 1}–${end} of ${claims.length}`;
    previous.disabled = state.start === 0; next.disabled = end === claims.length;
    if (paged && focused === next && next.disabled) previous.focus();
    else if (paged && focused === previous && previous.disabled) next.focus();
  }
  renderPage();
}

export function renderInspector(view) {
  const { inspector, scene } = view;
  const selected = scene.selected;
  const node = selected?.type === 'node' ? scene.nodes[selected.id] : null;
  if (view.facetReading?.facet !== node) view.facetReading = null;
  const claimScope = JSON.stringify(selected);
  if (inspector.dataset.focusScope !== claimScope) inspector.scrollTop = 0;
  inspector.replaceChildren();
  if (view.claimBrowser?.scope !== claimScope) view.claimBrowser = { scope: claimScope, start: 0 };
  inspector.dataset.focusScope = claimScope;
  if (!selected && scene.designView !== 'explore') {
    const { inspectorTitle, inspectorHint } = MAP_VIEWS[scene.designView];
    inspector.append(el('div', { className: 'map-kicker', text: 'Guided exploration' }),
      el('h2', { text: inspectorTitle }), p(inspectorHint));
    return;
  }
  if (!selected) {
    inspector.append(el('div', { className: 'map-kicker', text: 'Start with the big picture' }),
      el('h2', { text: 'Explore the design graph' }),
      p('Select a topic in Design graph to show its details and connections across Perspectives. Select a faded topic in Selected connections to reveal its paths. Select it again to hide its incident arrows.'),
      el('div', { className: 'map-notice' }, p('Arrows appear in Selected connections. Solid arrows show authored claims; dashed summaries connect visible topics when original endpoints are hidden. Select an arrow to inspect its original claims.')));
    return;
  }
  if (selected.type === 'edge') {
    const edge = view.connectionCanvas.edges.find(e => e.id === selected.id);
    if (!edge) { inspector.append(p('This connection is not visible in the current view.')); return; }
    inspector.append(el('div', { className: 'map-kicker', text: edge.category === 'summary' ? 'Derived visual summary' : 'Relationship Claim' }),
      el('h2', { text: edge.label || edge.predicate }),
      action(subjectLabel(scene, edge.source, edge.target), () => view.select(edge.source, { inspectOnly: true }), { dataset: { mapFocus: 'edge-source' } }), p('→'),
      action(subjectLabel(scene, edge.target, edge.source), () => view.select(edge.target, { inspectOnly: true }), { dataset: { mapFocus: 'edge-target' } }));
    if (edge.category === 'summary') inspector.append(p(`${summaryLabel(scene, edge)}. The claims below identify their original endpoints. This is a navigation summary; it does not assert a new claim about the topics or their kinds.`));
    renderClaims(view, edge.claims);
    if (edge.predicate === MAP_VIEWS.verification.targetClaims.predicate) {
      inspector.append(el('p', { className: 'map-fine', text: 'This connection identifies an intended test target. Read the test source to assess what its assertions check.' }));
    }
    return;
  }
  if (!node) return;
  if (node.node_kind === 'facet' && scene.inspectorOpen && !view.facetReading) {
    view.facetReading = { facet: node, ...facetArticle(node, { services: view.services, titleLevel: 2, inGraph: true, footer: referencedBy }) };
    view.facetReading.load();
  }
  inspector.append(el('div', { className: 'map-kicker', text: nodeKindLabel(node.node_kind) }),
    view.facetReading?.title ?? el('h2', { text: node.label }));
  if (node.node_kind !== 'aspect') inspector.append(p(discoveryLabel(scene, node)));
  inspector.append(el('nav', { className: 'map-owner-trail', attrs: { 'aria-label': 'Owning perspective and topic' } },
      ...ancestors(scene, node.id, true).reverse().map(id => action(scene.nodes[id].label, () => view.select(id, { inspectOnly: true }), { dataset: { mapFocus: `owner:${id}` } }))));
  if (node.node_kind === 'perspective') inspector.append(p(`Perspective ${node.version}`));
  if (node.node_kind === 'facet') {
    if (MAP_VIEWS[scene.designView].targetClaims?.sourceKinds.includes(node.facet_kind)) {
      const targets = view.designSelection.testTargets.get(node.id);
      inspector.append(el('h3', { text: 'Intended test targets' }), targets?.size
        ? el('ul', { className: 'map-test-targets' }, ...[...targets].map(id => el('li', { text: subjectLabel(scene, id, node.id) })))
        : p('No intended targets were discovered for this test.'));
    }
    if (view.facetReading) inspector.append(view.facetReading.status, view.facetReading.body);
    const internal = scene.internalClaimsByFacet.get(node.id);
    if (internal?.length) {
      const details = el('details', { className: 'map-source' }, el('summary', { text: `Relationships within this topic (${internal.length})` }));
      inspector.append(details);
      renderClaims(view, internal, details);
    }
    const summary = aspectSummary(scene, node.id);
    if (summary.missing.length) inspector.append(el('details', { className: 'map-source' },
      el('summary', { text: 'Section types not discovered' }),
      el('ul', {}, ...summary.missing.map(kind => el('li', { text: `${kind.label} · ${kind.required ? 'required' : 'optional'}${summary.complete ? '' : ' · discovery incomplete'}` })))));
  } else if (node.node_kind !== 'aspect') renderChildren(view, node);
  inspector.append(qualification(scene, node), sourceDisclosure(node, view.payload.provenance));
}

function renderChildren(view, node) {
  const childKind = node.node_kind === 'perspective' ? 'Topic types' : 'Topics';
  view.inspector.append(el('h3', { text: childKind }));
  const search = el('input', { type: 'search', dataset: { mapFocus: 'child-search' }, attrs: { placeholder: `Search ${childKind.toLowerCase()}…`, 'aria-label': `Search ${childKind}` } });
  const list = el('div', { className: 'map-children' });
  const state = view.scene.childBrowsers[node.id] ||= { search: '' };
  search.value = state.search;
  const render = () => {
    const focused = captureFocus(view.inspector);
    const matches = filterChildren(children(view.scene, node.id), state);
    list.replaceChildren(...matches.map(child => el('div', { className: 'map-child' },
      action(child.label, () => view.show(child.id), { dataset: { mapFocus: `child:${child.id}` } }),
      el('small', { text: discoveryLabel(view.scene, child) }))));
    if (!matches.length) list.append(p(state.search ? 'No match among discovered subjects.' : 'No subjects discovered.'));
    view.save(); restoreFocus(view.inspector, focused);
  };
  search.addEventListener('input', () => { state.search = search.value; render(); });
  view.inspector.append(search, list); render();
}
