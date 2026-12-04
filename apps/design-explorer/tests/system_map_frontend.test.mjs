// System Map presentation tests cover complete discovery, visual grouping,
// original claim direction, collapsed summaries, layout, and navigation state.
// Facet focus cases exercise independent upstream and downstream paths before visibility projection.
// The selected-connections projection reuses those paths and qualifies stacked layout and arrow routing.
// Synthetic instances isolate scene behavior; HTTP and browser tests use real corpus policies.
// Guided-view cases qualify Domain and design reading steps, primary-kind guidance,
// saved-state migration, kind filters, classification captions, force placement,
// interface bindings, and path emphasis.
import assert from 'node:assert/strict';
import { layoutDesign } from '../src/continuous_assurance_design_explorer/static/continuous-assurance/map/design-layout.mjs';
import { forcePositions, forceRoutes, forceGeometry, placeLabel } from '../src/continuous_assurance_design_explorer/static/continuous-assurance/map/force-layout.mjs';
import test from 'node:test';
import { createScene, ingest, groupId, children, reveal, collapse, expand, expandToFacets, showPerspectives, selectNode,
  visibleNodes, projectEdges, filterChildren, aspectSummary, discoveryLabel, summaryLabel, subjectLabel } from '../src/continuous_assurance_design_explorer/static/continuous-assurance/map/model.mjs';
import { layoutScene, fitBounds, comparePerspectives } from '../src/continuous_assurance_design_explorer/static/continuous-assurance/map/layout.mjs';
import { MapPersistence, returnScene } from '../src/continuous_assurance_design_explorer/static/continuous-assurance/map/persistence.mjs';
import { facetReachability, toggleFacetPaths } from '../src/continuous_assurance_design_explorer/static/continuous-assurance/map/reachability.mjs';
import { selectionEmphasis } from '../src/continuous_assurance_design_explorer/static/continuous-assurance/map/emphasis.mjs';
import { connectionScene, layoutConnections, revealedEdges } from '../src/continuous_assurance_design_explorer/static/continuous-assurance/map/selected-connections.mjs';
import { apiHrefForLocation, mapHref, mapViewForQuery, payloadMatchesRoute, routeForLocation } from '../src/continuous_assurance_design_explorer/static/continuous-assurance/routing.mjs';
import { designSelection, designKindChoices, designKinds, designKindsForSubject, offeredCapabilityRelation, readingStepForSubject } from '../src/continuous_assurance_design_explorer/static/continuous-assurance/map/design-views.mjs';
import { MAP_VIEWS } from '../src/continuous_assurance_design_explorer/static/continuous-assurance/map/view-definitions.mjs';
import { READING_STEPS, readingStep, readingStepCustomized, kindSelectionCustomized, readingStepGuidance, designStateKey } from '../src/continuous_assurance_design_explorer/static/continuous-assurance/map/reading-steps.mjs';
import { facetClassificationLabel } from '../src/continuous_assurance_design_explorer/static/continuous-assurance/map/classification-filters.mjs';

function fixture() {
  const scene = createScene();
  ingest(scene, { nodes: ['a', 'b'].flatMap(p => [
    { id: p, label: p, node_kind: 'perspective', area_id: p, dependencies: p === 'a' ? [{ target: 'b' }] : [] },
    { id: `${p}/f`, label: 'Facet', node_kind: 'facet', facet_kind: 'kind:facet', owner: p },
    { id: `${p}/f/x`, label: 'Aspect', node_kind: 'aspect', aspect_kind: 'kind:facet:x', owner: `${p}/f` },
  ]), facet_kinds: ['a', 'b'].map(p => ({ id: 'kind:facet', perspective: p, label: 'Facet kind',
    aspects: [{ id: 'kind:facet:x', label: 'X', required: true }, { id: 'kind:facet:y', label: 'Y', required: false }] })),
  discovery: ['a', 'b'].map(perspective => ({ perspective, inventory_complete: true, relationships_complete: true, definitions_complete: true })),
  claims: [
    { id: 'forward', source: 'a/f/x', target: 'b/f/x', predicate: 'satisfies' },
    { id: 'backward', source: 'b/f/x', target: 'a/f/x', predicate: 'satisfies' },
    { id: 'facet', source: 'a/f', target: 'b/f', predicate: 'satisfies' },
  ] });
  return scene;
}

const corpusVisible = scene => visibleNodes(scene).filter(n => n.node_kind !== 'facet-kind').map(n => n.id);

test('predicate captions avoid cards and each other while unobstructed captions stay on their arrows', () => {
  const obstacles = [
    { x: -340, y: 0, width: 340, height: 92 },
    { x: 48, y: 0, width: 340, height: 92 },
    { x: -140, y: 140, width: 340, height: 92 },
  ];
  const intersects = (a, b) => a.x < b.x + b.width && b.x < a.x + a.width
    && a.y < b.y + b.height && b.y < a.y + a.height;
  const free = { x: 60, y: -80, width: 220, height: 22 };
  assert.deepEqual(placeLabel(free, obstacles), free);
  for (const x of [-180, -100, 20, 70, 90]) {
    const preferred = { x, y: 64, width: 220, height: 22 };
    const placed = placeLabel(preferred, obstacles);
    assert.deepEqual(placeLabel(preferred, obstacles), placed, 'Placement is deterministic');
    assert(obstacles.every(obstacle => !intersects(placed, obstacle)), 'Full captions must not cover cards or earlier captions');
    obstacles.push(placed);
  }
});

test('map deep links request discovery before resolving the focus', () => {
  const location = new URL(mapHref('snapshot', 'a/f/x'), 'http://localhost');
  assert.equal(apiHrefForLocation(location), '/api/design-explorer/continuous-assurance/system-map?snapshot_id=snapshot');
  assert(payloadMatchesRoute(routeForLocation(location), { kind: 'continuous-assurance-map' }));
});

test('Domain links use a bare flag alongside the snapshot and optional focus', () => {
  const href = mapHref('snapshot', 'rule & scope', 'domain');
  assert.equal(href, '/continuous-assurance/system-map/?snapshot_id=snapshot&focus_id=rule+%26+scope&domain');
  const location = new URL(href, 'http://localhost');
  assert.equal(mapViewForQuery(location.searchParams), 'domain');
  assert.equal(apiHrefForLocation(location), '/api/design-explorer/continuous-assurance/system-map?snapshot_id=snapshot');
  assert.equal(mapViewForQuery(new URLSearchParams()), null);
  for (const design of ['high-level', 'low-level']) {
    const link = new URL(mapHref('snapshot', null, design), 'http://localhost');
    assert.equal(link.search, `?snapshot_id=snapshot&design=${design}`);
    assert.equal(mapViewForQuery(link.searchParams), design);
  }
});

test('every System Map view can be linked and restored from session state', () => {
  for (const mode of Object.keys(MAP_VIEWS)) {
    const url = new URL(mapHref('snapshot', null, mode), 'http://localhost');
    assert.equal(mapViewForQuery(url.searchParams), mode);
    assert.equal(createScene({ designView: mode }).designView, mode);
  }
  assert.equal(mapViewForQuery(new URL(mapHref('snapshot'), 'http://localhost').searchParams), null);
  assert.equal(mapViewForQuery(new URLSearchParams('domain&design=low-level')), 'domain');
  assert.equal(mapViewForQuery(new URLSearchParams('design=domain')), null);
  assert.equal(mapViewForQuery(new URLSearchParams('design=toString')), null);
  assert.equal(createScene({ designView: 'toString' }).designView, 'explore');
});

test('the facet overview opens all kinds, including empty groups, with aspects collapsed', () => {
  const scene = fixture();
  ingest(scene, { nodes: [], facet_kinds: [{ id: 'kind:empty', perspective: 'a', label: 'Empty', aspects: [] }] });
  expandToFacets(scene);
  assert.deepEqual(corpusVisible(scene), ['a', 'a/f', 'b', 'b/f']);
  assert(scene.expanded.includes(groupId('a', 'kind:empty')));
  collapse(scene, groupId('a', 'kind:facet'));
  assert.deepEqual(corpusVisible(scene), ['a', 'b', 'b/f']);
  reveal(scene, 'b/f/x');
  expandToFacets(scene);
  assert.deepEqual(corpusVisible(scene), ['a', 'a/f', 'b', 'b/f']);
});

test('Perspective expansion discovers kinds, kind expansion reveals every facet, and facets retain canonical owners', () => {
  const scene = fixture();
  ingest(scene, { nodes: Array.from({ length: 250 }, (_, i) => ({ id: `a/f-${i}`, owner: 'a', node_kind: 'facet', facet_kind: 'kind:facet' })) });
  expand(scene, 'a');
  assert.deepEqual(visibleNodes(scene).filter(n => n.node_kind === 'facet-kind').map(n => n.id), [groupId('a', 'kind:facet')]);
  assert(!visibleNodes(scene).some(n => n.node_kind === 'facet'));
  expand(scene, groupId('a', 'kind:facet'));
  assert.equal(visibleNodes(scene).filter(n => n.node_kind === 'facet').length, 251);
  assert.equal(scene.nodes['a/f-249'].owner, 'a');
  assert.equal(discoveryLabel(scene, scene.nodes['a']), '251 topics loaded');
  collapse(scene, 'a');
  assert.equal(discoveryLabel(scene, scene.nodes['a']), '251 topics loaded');
  assert(reveal(scene, 'a/f/x'));
  assert.equal(visibleNodes(scene).filter(n => n.node_kind === 'facet').length, 251);
  assert(!visibleNodes(scene).some(n => n.id === 'a/f/x'));
});

test('definitions preserve empty kinds and aspect denominators independently of collapse', () => {
  const scene = fixture();
  ingest(scene, { nodes: [], facet_kinds: [{ id: 'kind:empty', perspective: 'a', label: 'Empty', aspects: [] }] });
  assert.equal(children(scene, 'a').length, 2);
  assert.equal(discoveryLabel(scene, scene.nodes[groupId('a', 'kind:empty')]), '0 topics loaded');
  assert.equal(discoveryLabel(scene, scene.nodes['a/f']), '1 of 2 sections loaded');
  reveal(scene, 'a/f/x'); collapse(scene, 'a/f');
  assert.equal(discoveryLabel(scene, scene.nodes['a/f']), '1 of 2 sections loaded');
  assert.deepEqual(aspectSummary(scene, 'a/f').missing, [{ id: 'kind:facet:y', label: 'Y', required: false }]);
  delete scene.nodes['a/f/x'];
  ingest(scene, { nodes: [] });
  assert.equal(aspectSummary(scene, 'a/f').missing[0].required, true);
  scene.discovery.a.inventory_complete = false;
  assert.match(discoveryLabel(scene, scene.nodes['a/f']), /^At least 0 of 2/);
  assert.equal(aspectSummary(scene, 'a/f').complete, false);
  scene.nodes[groupId('a', 'kind:facet')].aspect_kinds = null;
  assert.match(discoveryLabel(scene, scene.nodes['a/f']), /of \? sections/);
});

test('direct claims remain distinct from rollups, which group only identical predicates and directions', () => {
  const scene = fixture();
  scene.claims.second = { ...scene.claims.forward, id: 'second' };
  reveal(scene, 'a/f'); reveal(scene, 'b/f');
  const edges = projectEdges(scene);
  const summary = edges.find(e => e.source === 'a/f' && e.target === 'b/f' && e.category === 'summary');
  assert.equal(summary.claims.length, 2);
  assert(edges.some(e => e.source === 'a/f' && e.target === 'b/f' && e.category === 'claim' && e.claims.length === 1));
  assert(edges.some(e => e.source === 'b/f' && e.target === 'a/f' && e.category === 'summary'));
  reveal(scene, 'a/f/x'); reveal(scene, 'b/f/x');
  assert.deepEqual(projectEdges(scene), edges);
  assert.equal(summary.claims[0].source, 'a/f/x');
  assert(!edges.some(e => e.category === 'dependency'));
  assert(edges.every(e => scene.nodes[e.source].node_kind !== 'facet-kind' && scene.nodes[e.target].node_kind !== 'facet-kind'));
});

test('kind rollups split into the visible Facets without duplicating supporting claims', () => {
  const scene = fixture();
  const aKind = groupId('a', 'kind:facet'), bKind = groupId('b', 'kind:facet');
  ingest(scene, { nodes: [
    { id: 'b/g', label: 'Another Facet', node_kind: 'facet', facet_kind: 'kind:facet', owner: 'b' },
    { id: 'b/g/x', label: 'Another Aspect', node_kind: 'aspect', owner: 'b/g' },
  ], claims: [
    { id: 'another', source: 'a/f/x', target: 'b/g/x', predicate: 'satisfies',
      context: 'Separate supporting claim', conditions: [{ when: 'active' }], evidence: ['source:example'] },
    { id: 'other-predicate', source: 'a/f/x', target: 'b/f/x', predicate: 'supports' },
  ] });
  expand(scene, 'a'); expand(scene, 'b');
  const stages = [
    { expand: [], endpoints: [[aKind, bKind], [aKind, bKind], [aKind, bKind]] },
    { expand: [aKind], endpoints: [['a/f', bKind], ['a/f', bKind], ['a/f', bKind]] },
    { expand: [bKind], endpoints: [['a/f', 'b/f'], ['a/f', 'b/g'], ['a/f', 'b/f']] },
  ];
  for (const stage of stages) {
    stage.expand.forEach(id => expand(scene, id));
    const edges = projectEdges(scene).filter(edge => edge.category !== 'dependency');
    // Every discovered original claim appears once, including opposite direction
    // and different predicate records; projection preserves all support metadata.
    assert.deepEqual(edges.flatMap(edge => edge.claims).sort((a, b) => a.id.localeCompare(b.id)),
      Object.values(scene.claims).sort((a, b) => a.id.localeCompare(b.id)));
    for (const [index, id] of ['forward', 'another', 'facet'].entries()) {
      const edge = edges.find(edge => edge.claims.some(claim => claim.id === id));
      assert.deepEqual([edge.source, edge.target], stage.endpoints[index]);
      const claim = scene.claims[id];
      assert.equal(edge.category, edge.source === claim.source && edge.target === claim.target ? 'claim' : 'summary');
    }
    assert(edges.every(edge => edge.claims.every(claim => claim.predicate === edge.predicate)));
    const backward = edges.find(edge => edge.claims.some(claim => claim.id === 'backward'));
    assert.deepEqual([backward.source, backward.target], stage.endpoints[0].toReversed());
    if (stage === stages[0]) {
      const summary = edges.find(edge => edge.source === aKind && edge.predicate === 'satisfies');
      assert.equal(edges.length, 3);
      assert.equal(summaryLabel(scene, summary), 'Derived from 3 relationships');
    }
  }
  // Collapse overrides retained descendant expansion, then reopening restores it.
  collapse(scene, aKind); collapse(scene, bKind);
  assert.equal(projectEdges(scene).filter(edge => edge.category === 'summary').length, 3);
  expand(scene, aKind); expand(scene, bKind);
  assert(projectEdges(scene).every(edge => scene.nodes[edge.source].node_kind === 'facet'));
});

test('kind summaries respect Perspective visibility and never attach hidden claims to frames', () => {
  const scene = fixture();
  expand(scene, 'a'); expand(scene, 'b');
  assert.equal(projectEdges(scene).length, 2);
  scene.hiddenPerspectives = ['b'];
  assert.deepEqual(projectEdges(scene), []);
  scene.hiddenPerspectives = [];
  collapse(scene, 'b');
  assert.deepEqual(projectEdges(scene), []);
});

test('same-Perspective rollups connect different kinds and preserve unknown-definition groups', () => {
  const scene = fixture();
  ingest(scene, { nodes: [{ id: 'a/g', label: 'Other kind', owner: 'a', node_kind: 'facet', facet_kind: 'kind:other' }],
    claims: [{ id: 'local', source: 'a/f/x', target: 'a/g', predicate: 'supports' }] });
  expand(scene, 'a');
  const edge = projectEdges(scene).find(edge => edge.claims.some(claim => claim.id === 'local'));
  assert.equal(edge.source, groupId('a', 'kind:facet'));
  assert.equal(edge.target, groupId('a', 'kind:other'));
  assert.equal(edge.category, 'summary');
  assert.equal(scene.nodes[edge.target].aspect_kinds, null);
  assert.equal(summaryLabel(scene, edge), 'Derived from 1 section relationship');
  assert.equal(subjectLabel(scene, 'a/f/x'), 'Facet · Aspect');
  assert.equal(subjectLabel(scene, 'a/g'), 'Other kind');
  assert.equal(subjectLabel(scene, 'unavailable'), 'unavailable');
});

test('endpoint names distinguish Perspectives without duplicating local owner context', () => {
  const scene = fixture();
  for (const p of ['a', 'b']) {
    const peer = p === 'a' ? 'b' : 'a';
    assert.equal(subjectLabel(scene, groupId(p, 'kind:facet')), `${p} · Facet kind`);
    assert.equal(subjectLabel(scene, `${p}/f`, `${peer}/f`), `${p} · Facet`);
    assert.equal(subjectLabel(scene, `${p}/f/x`, `${peer}/f/x`), `${p} · Facet · Aspect`);
    assert.equal(subjectLabel(scene, `${p}/f/x`, `${p}/f`), 'Facet · Aspect');
    assert.equal(subjectLabel(scene, p, peer), p);
  }
  assert.equal(subjectLabel(scene, 'unavailable', 'a/f'), 'unavailable');
});

test('same-Perspective facet and aspect relationships appear without creating summary self-loops', () => {
  const scene = fixture();
  ingest(scene, { nodes: [{ id: 'a/g', owner: 'a', node_kind: 'facet', facet_kind: 'kind:facet' },
    { id: 'a/g/x', owner: 'a/g', node_kind: 'aspect', aspect_kind: 'kind:facet:x' }],
  claims: [{ id: 'local', source: 'a/f/x', target: 'a/g/x', predicate: 'supports' }] });
  expand(scene, 'a');
  assert(!projectEdges(scene).some(e => e.claims.some(c => c.id === 'local')));
  expand(scene, groupId('a', 'kind:facet'));
  assert(projectEdges(scene).some(e => e.source === 'a/f' && e.target === 'a/g' && e.category === 'summary'));
  reveal(scene, 'a/f/x'); reveal(scene, 'a/g/x');
  assert(projectEdges(scene).some(e => e.claims.some(c => c.source === 'a/f/x' && c.target === 'a/g/x')));
});

test('Perspective filters handle a large discovered scene', () => {
  const scene = fixture(); reveal(scene, 'a/f/x'); selectNode(scene, 'a/f/x');
  scene.hiddenPerspectives = ['a']; reveal(scene, 'b/f/x'); selectNode(scene, 'b/f/x');
  assert.equal(projectEdges(scene).length, 0);
  assert(showPerspectives(scene, ['a']));
  assert.deepEqual(corpusVisible(scene).sort(), ['a', 'a/f', 'b', 'b/f']);
});

test('saved navigation discards legacy trails and retired overview arrows', () => {
  const trail = ['a/f', 'b/f'];
  for (const viewport of [undefined, 'overview', 'connections']) {
    const selected = { type: 'edge', id: 'edge', viewport };
    const scene = createScene({ trail, selected, connectionRoot: 'a/f' });
    assert.deepEqual(scene.selected, viewport === 'connections' ? selected : null);
    assert.equal(scene.connectionRoot, 'a/f');
    assert.equal(scene.trail, undefined);
  }
  assert.deepEqual(trail, ['a/f', 'b/f']);
  const selected = { type: 'node', id: 'a/f' };
  assert.deepEqual(createScene({ selected }).selected, selected);
});

test('search covers every discovered child without a result-window cap', () => {
  const nodes = Array.from({ length: 250 }, (_, i) => ({ id: `facet/${i}`, label: 'Repeated label', facet_kind: 'kind:facet' }));
  assert.deepEqual(filterChildren(nodes), nodes);
  assert.equal(filterChildren(nodes, { search: 'facet/249' })[0].id, 'facet/249');
});

test('indexed child, count, and facet focus lookups avoid scanning unrelated nodes', () => {
  const scene = fixture();
  const added = { id: 'a/second', owner: 'a', node_kind: 'facet', facet_kind: 'kind:facet' };
  ingest(scene, { nodes: [added] });
  ingest(scene, { nodes: [added] });
  scene.nodes = new Proxy(scene.nodes, { ownKeys() { throw new Error('Child and count lookups must not scan the corpus'); } });
  assert.deepEqual(children(scene, groupId('a', 'kind:facet')).map(n => n.id), ['a/f', 'a/second']);
  assert.deepEqual(children(scene, 'a/f').map(n => n.id), ['a/f/x']);
  assert.equal(discoveryLabel(scene, scene.nodes.a), '2 topics loaded');
  assert.equal(discoveryLabel(scene, scene.nodes[groupId('a', 'kind:facet')]), '2 topics loaded');
  assert.equal(discoveryLabel(scene, scene.nodes['a/f']), '1 of 2 sections loaded');
  const reached = facetReachability(scene, 'a/f');
  assert(reached.nodes.has('a/f/x'));
  assert(reached.nodes.has('b/f/x'));
});

test('Fit includes nested frames; layout separates siblings and retains unaffected anchors', () => {
  const scene = fixture(); const first = layoutScene(scene, ['a', 'b']);
  reveal(scene, 'a/f/x'); const second = layoutScene(scene, ['a', 'b']);
  assert.deepEqual(second.nodes.map(n => n.id), ['a', groupId('a', 'kind:facet'), 'a/f', 'b']);
  assert.deepEqual(second.boxes.get('b'), first.boxes.get('b'));
  const fit = fitBounds(second.bounds, 800, 500);
  assert(Math.abs(fit.width / fit.height - 1.6) < .0001);
  for (const box of second.boxes.values()) {
    assert(box.x >= fit.x && box.y >= fit.y);
    assert(box.x + box.width <= fit.x + fit.width && box.y + box.height <= fit.y + fit.height);
  }
  const facet = second.boxes.get('a/f'), group = second.boxes.get(groupId('a', 'kind:facet'));
  assert(facet.x > group.x && facet.y > group.y && facet.y + facet.height < group.y + group.height);
});

test('six Perspective columns follow navigation order and stay fixed across disclosure and saved layouts', () => {
  const scene = createScene({ positions: { f: { x: -600, y: 240 }, a: { x: 4000, y: 1000 } } });
  assert(!('positions' in scene));
  const order = ['d', 'a', 'c', 'f', 's', 'v'];
  ingest(scene, { nodes: [...order].reverse().flatMap(id => [
    { id, area_id: id, node_kind: 'perspective' },
    { id: `${id}/facet`, owner: id, facet_kind: 'kind', node_kind: 'facet' },
    { id: `${id}/facet/aspect`, owner: `${id}/facet`, node_kind: 'aspect' },
  ]) });
  expandToFacets(scene);
  const first = layoutScene(scene, order);
  assert.deepEqual(first.frames.map(frame => frame.id), order);
  for (const [index, frame] of first.frames.entries()) {
    if (index) {
      const previous = first.frames[index - 1];
      const gap = frame.x - previous.x - previous.width;
      assert(gap > 0 && gap < previous.width / 4, 'Small Perspectives must not reserve unused column space');
    }
    assert.equal(frame.y, 0);
  }
  reveal(scene, 'd/facet/aspect');
  collapse(scene, groupId('c', 'kind'));
  scene.hiddenPerspectives = ['a'];
  const next = layoutScene(scene, order);
  assert.equal(next.boxes.get('d').height, first.boxes.get('d').height);
  assert(next.boxes.get('c').height < first.boxes.get('c').height);
  for (const frame of next.frames) {
    const before = first.boxes.get(frame.id);
    assert.deepEqual([frame.x, frame.y], [before.x, before.y]);
  }
  assert(!next.boxes.has('a'));
  assert.deepEqual(layoutScene(scene, order).frames, next.frames);
});

test('Perspective columns switch after eight Facets while preserving intact groups and stable anchors', () => {
  const scene = createScene();
  const cases = [[0, 2, 1], [1, 1, 1], [8, 3, 1], [9, 3, 2], [12, 1, 1]];
  for (const [count, kinds] of cases) {
    const owner = `p${count}`;
    ingest(scene, { nodes: [
      { id: owner, node_kind: 'perspective' },
      ...Array.from({ length: count }, (_, i) => ({ id: `${owner}/f${i}`, owner,
        node_kind: 'facet', facet_kind: `kind${i % kinds}` })),
    ], facet_kinds: Array.from({ length: kinds }, (_, i) => ({ id: `kind${i}`, perspective: owner, aspects: [] })) });
  }
  expandToFacets(scene);
  const initial = layoutScene(scene);
  for (const [count, kinds, columns] of cases) {
    const frame = initial.boxes.get(`p${count}`);
    const groups = Array.from({ length: kinds }, (_, i) => initial.boxes.get(groupId(frame.id, `kind${i}`)));
    assert.equal(new Set(groups.map(box => box.x)).size, columns, `${count} Facets in ${kinds} kinds`);
    assert.equal(initial.nodes.filter(node => node.node_kind === 'facet' && node.owner === frame.id).length, count);
    const rightEdge = Math.max(...groups.map(box => box.x + box.width));
    assert(frame.x + frame.width > rightEdge && frame.x + frame.width - rightEdge <= 32);
  }
  assert(initial.boxes.get('p9').height < initial.boxes.get('p8').height,
    'The second column must reduce vertical length for a larger inventory with the same kinds');
  collapse(scene, groupId('p9', 'kind1'));
  scene.hiddenPerspectives = ['p8'];
  const collapsed = layoutScene(scene);
  for (const frame of collapsed.frames) {
    const before = initial.boxes.get(frame.id);
    assert.deepEqual([frame.x, frame.width], [before.x, before.width]);
  }
  for (let i = 0; i < 3; i++) {
    const id = groupId('p9', `kind${i}`);
    assert.equal(collapsed.boxes.get(id).x, initial.boxes.get(id).x);
  }
});

test('empty kinds do not widen a Perspective with one populated group', () => {
  const scene = fixture();
  ingest(scene, { nodes: Array.from({ length: 8 }, (_, i) => ({ id: `a/f${i}`, owner: 'a',
    node_kind: 'facet', facet_kind: 'kind:facet' })) });
  expandToFacets(scene);
  const before = layoutScene(scene);
  ingest(scene, { nodes: [], facet_kinds: [{ id: 'kind:empty', perspective: 'a', label: 'Empty', aspects: [] }] });
  expandToFacets(scene);
  const after = layoutScene(scene);
  assert.equal(scene.facetsByPerspective.a.length, 9);
  assert.equal(after.boxes.get('a').width, before.boxes.get('a').width);
  assert.equal(after.boxes.get('b').x, before.boxes.get('b').x);
  const populated = after.boxes.get(groupId('a', 'kind:facet'));
  const empty = after.boxes.get(groupId('a', 'kind:empty'));
  assert.equal(empty.x, populated.x);
  assert(empty.y > populated.y + populated.height, 'The empty kind remains visible below the populated group');
});

test('two Facet-kind columns use compact spacing and wrap below either taller group', () => {
  for (const taller of ['first', 'second']) {
    const scene = createScene();
    ingest(scene, { nodes: [
      { id: 'a', node_kind: 'perspective' },
      ...['first', 'second', 'third'].flatMap(kind => [
        { id: kind, owner: 'a', node_kind: 'facet', facet_kind: kind },
        { id: `${kind}/aspect`, owner: kind, node_kind: 'aspect' },
        ...[1, 2].map(i => ({ id: `${kind}/${i}`, owner: 'a', node_kind: 'facet', facet_kind: kind })),
      ]),
    ] });
    expandToFacets(scene); reveal(scene, `${taller}/aspect`);
    const { boxes } = layoutScene(scene);
    const frame = boxes.get('a');
    const [left, right, next] = ['first', 'second', 'third'].map(kind => boxes.get(groupId('a', kind)));
    assert(right.x > left.x + left.width);
    assert(right.x - left.x - left.width < 40, 'Columns no longer reserve arrow-routing gutters');
    assert.equal(left.y, right.y);
    assert.equal(next.x, left.x);
    assert(next.y > Math.max(left.y + left.height, right.y + right.height), 'The next row must clear both groups');
    for (const box of [left, right, next]) {
      assert(box.x > frame.x && box.x + box.width < frame.x + frame.width);
      assert(box.y > frame.y && box.y + box.height < frame.y + frame.height);
    }
  }
});

test('configured areas precede additional areas consistently even when the catalog is unavailable', () => {
  const scene = createScene();
  ingest(scene, { nodes: ['z', 'a', 'd', 'b'].map(id => ({ id, area_id: id, node_kind: 'perspective' })) });
  const order = ['b', 'd'];
  assert.deepEqual(Object.values(scene.nodes).sort((a, b) => comparePerspectives(a, b, order)).map(node => node.id), ['b', 'd', 'a', 'z']);
  assert.deepEqual(layoutScene(scene, order).frames.map(frame => frame.id), ['b', 'd', 'a', 'z']);
});

test('return state stores navigation without persisting captured graph contents', () => {
  const scene = fixture(); reveal(scene, 'a/f/x'); selectNode(scene, 'a/f/x');
  scene.claims.forward.context = 'x'.repeat(600_000);
  const saved = returnScene(scene);
  assert(!saved.nodes); assert(!saved.claims); assert(!saved.discovery);
  assert(!('positions' in saved));
  assert.deepEqual(saved.expanded, scene.expanded); assert.deepEqual(saved.selected, scene.selected);
  assert(JSON.stringify(saved).length < 1000);
});

test('returning to an older map discards predicate filters and restores all qualifying connections', () => {
  const original = fixture();
  expandToFacets(original); selectNode(original, 'a/f');
  original.connectionRoot = 'a/f';
  const scene = createScene({ ...returnScene(original), predicates: ['unknown'] });
  ingest(scene, { nodes: Object.values(original.nodes), claims: Object.values(original.claims) });
  assert.equal('predicates' in scene, false);
  assert.deepEqual(scene.selected, original.selected);
  const reached = facetReachability(scene, scene.connectionRoot, ['a', 'b']);
  assert.deepEqual([...reached.facets].sort(), ['a/f', 'b/f']);
  assert.deepEqual([...reached.claims].sort(), ['backward', 'facet', 'forward']);
  assert.deepEqual(projectEdges(connectionScene(scene, reached)).flatMap(edge => edge.claims.map(claim => claim.id)).sort(),
    ['backward', 'facet', 'forward']);
});

test('map saving coalesces viewport changes and flushes before navigation', t => {
  t.mock.timers.enable({ apis: ['setTimeout'] });
  const scene = fixture(), writes = [];
  const persistence = new MapPersistence(scene, 'snapshot', () => {}, { setItem: (key, value) => writes.push(JSON.parse(value)), removeItem() {} });
  for (let i = 0; i < 100; i++) { scene.viewBox = { x: i }; persistence.schedule(); }
  assert.equal(writes.length, 0); t.mock.timers.tick(200);
  assert.equal(writes.length, 1); assert.equal(writes[0].viewBox.x, 99);
  scene.viewBox.x = 100; persistence.schedule(); persistence.flush();
  t.mock.timers.tick(200); assert.equal(writes.length, 2); assert.equal(writes[1].viewBox.x, 100);
});

test('browser storage failures invalidate stale navigation and offer recovery', () => {
  for (const failure of ['quota', 'unavailable']) {
    const scene = fixture(), values = new Map(), notices = []; let reject = false;
    const storage = { setItem(key, value) { if (reject) throw new Error('QuotaExceededError'); values.set(key, value); }, removeItem: key => values.delete(key) };
    const persistence = new MapPersistence(scene, 'snapshot', message => notices.push(message), storage);
    assert(persistence.flush());
    if (failure === 'quota') reject = true; else persistence.storage = null;
    scene.viewBox = { x: 100 }; assert.equal(persistence.flush(), false);
    if (failure === 'quota') assert.equal(values.size, 0);
    assert.match(notices.at(-1), /without the current exploration/);
    reject = false; persistence.storage = storage; assert(persistence.flush());
  }
});

const reachabilityOrder = ['d', 'a', 'c', 'i', 's', 'v'];

function reachabilityFixture() {
  const scene = createScene();
  const subjects = {
    d: ['concept', 'rule'], a: ['main', 'peer', 'third', 'return', 'far', 'isolated'],
    c: ['component', 'other', 'peercomponent', 'separate'], i: ['boundary'],
    s: ['store'], v: ['check', 'separate'],
  };
  ingest(scene, { nodes: Object.entries(subjects).flatMap(([perspective, facets]) => [
    { id: perspective, area_id: perspective, node_kind: 'perspective', dependencies: [{ target: 'v' }] },
    ...facets.flatMap(name => [
      { id: `${perspective}/${name}`, owner: perspective, node_kind: 'facet', facet_kind: 'kind' },
      ...['x', 'y'].map(aspect => ({ id: `${perspective}/${name}/${aspect}`,
        owner: `${perspective}/${name}`, node_kind: 'aspect' })),
    ]),
  ]), claims: [
    ['domain', 'd/concept/x', 'a/main/x', 'supports'],
    ['domain-peer', 'd/concept/x', 'd/rule/x', 'supports'],
    ['root-peer', 'a/main/x', 'a/peer/x', 'supports'],
    ['peer-leak', 'a/peer/x', 'a/third/x', 'supports'],
    ['component', 'a/main', 'c/component/x', 'implements'],
    ['component-peer', 'c/component/x', 'c/other/x', 'supports'],
    ['interface', 'c/component/x', 'i/boundary', 'uses'],
    ['state', 's/store/x', 'i/boundary/x', 'represents'],
    ['check', 'v/check/x', 's/store/x', 'examines'],
    ['cycle', 'v/check/x', 'd/concept/x', 'examines'],
    ['return', 'd/concept', 'a/return', 'supports'],
    ['return-leak', 'a/return', 'a/far', 'supports'],
    ['separate', 'c/separate', 'v/separate', 'supports'],
    ['peercomponent', 'a/peer', 'c/peercomponent', 'implements'],
    ['inner', 'a/main/x', 'a/main/y', 'supports'],
  ].map(([id, source, target, predicate]) => ({ id, source, target, predicate })) });
  return scene;
}

test('facet focus follows upstream and downstream paths independently without reversing Perspective order', () => {
  const scene = reachabilityFixture();
  const connected = ['d/concept', 'a/main', 'c/component', 'i/boundary', 's/store', 'v/check'];
  for (const [root, additional] of [
    ['d/concept', ['d/rule', 'a/return']], ['a/main', ['a/peer', 'c/peercomponent']],
    ['i/boundary', []], ['v/check', []],
  ]) {
    const focus = facetReachability(scene, root, reachabilityOrder);
    assert.deepEqual([...focus.facets].sort(), [...connected, ...additional].sort(), root);
    assert.equal(focus.claims.has('cycle'), root === 'd/concept' || root === 'v/check',
      'A direct skipped-column connection qualifies only on a path that does not reverse');
    assert(!focus.claims.has('peer-leak'));
    assert(!focus.claims.has('return-leak'));
    assert(!focus.claims.has('component-peer'));
    assert.equal(focus.claims.has('domain-peer'), root === 'd/concept');
    assert.equal(focus.claims.has('root-peer'), root === 'a/main');
    assert.equal(focus.claims.has('return'), root === 'd/concept',
      'Upstream context cannot lead back downstream to a sibling branch');
  }
  assert(facetReachability(scene, 'a/main', reachabilityOrder).claims.has('inner'));
  const isolated = facetReachability(scene, 'a/isolated', reachabilityOrder);
  assert.deepEqual([...isolated.facets], ['a/isolated']);
  assert.equal(isolated.claims.size, 0);
});

test('a qualifying alternate path reaches a facet without highlighting its excluded local connection', () => {
  const scene = reachabilityFixture();
  ingest(scene, { nodes: [], claims: [{ id: 'reversal', source: 'v/check', target: 'c/other', predicate: 'examines' }] });
  assert(!facetReachability(scene, 'a/main', reachabilityOrder).facets.has('c/other'),
    'A downstream path cannot turn upstream even while remaining downstream of the root');
  ingest(scene, { nodes: [], claims: [{ id: 'alternate', source: 'a/main', target: 'c/other', predicate: 'implements' }] });
  const focus = facetReachability(scene, 'a/main', reachabilityOrder);
  assert(focus.facets.has('c/other'));
  assert(focus.claims.has('alternate'));
  assert(focus.claims.has('reversal'), 'The alternate path now reaches Verification without reversing');
  assert(!focus.claims.has('component-peer'));
});

test('facet paths use configured column order, including additional Perspectives', () => {
  const scene = reachabilityFixture();
  const order = ['d', 'a', 's', 'c', 'i'];
  const focus = facetReachability(scene, 'a/main', order);
  assert(focus.facets.has('i/boundary'));
  assert(!focus.facets.has('s/store'), 'State lies before the reached Interface in this configured order');
  assert(!focus.facets.has('v/check'), 'An upstream Domain facet cannot start a downstream path');
  const verification = facetReachability(scene, 'v/check', order);
  assert(verification.facets.has('s/store'), 'Additional areas follow configured areas as on the canvas');
  assert(!verification.facets.has('i/boundary'), 'An upstream path cannot turn toward a later column');
});

test('facet paths share the canvas fallback order for areas outside the configured sequence', () => {
  const scene = createScene();
  ingest(scene, { nodes: ['a', 'sec', 'ops'].flatMap(id => [
    { id, area_id: id, node_kind: 'perspective' },
    { id: `${id}/f`, owner: id, node_kind: 'facet', facet_kind: 'kind' },
  ]), claims: [
    { id: 'start', source: 'a/f', target: 'sec/f', predicate: 'supports' },
    { id: 'extra', source: 'sec/f', target: 'ops/f', predicate: 'supports' },
  ] });
  for (const [order, columns, facets, claims] of [
    [['a'], ['a', 'ops', 'sec'], ['a/f', 'sec/f'], ['start']],
    [['a', 'sec', 'ops'], ['a', 'sec', 'ops'], ['a/f', 'ops/f', 'sec/f'], ['extra', 'start']],
  ]) {
    assert.deepEqual(layoutScene(scene, order).frames.map(frame => frame.id), columns);
    const focus = facetReachability(scene, 'a/f', order);
    assert.deepEqual([...focus.facets].sort(), facets);
    assert.deepEqual([...focus.claims].sort(), claims);
  }
});

test('collapse and visibility do not change reachability or connect siblings through a presentation group', () => {
  const scene = reachabilityFixture();
  expandToFacets(scene);
  const before = facetReachability(scene, 'a/main', reachabilityOrder);
  reveal(scene, 'c/component/x');
  collapse(scene, groupId('c', 'kind'));
  scene.hiddenPerspectives = ['i'];
  const after = facetReachability(scene, 'a/main', reachabilityOrder);
  assert.deepEqual(after, before);
  assert(after.nodes.has(groupId('c', 'kind')));
  assert(after.nodes.has('c/component/x'));
  assert(!after.nodes.has('c/separate'));
  assert(!after.facets.has('v/separate'), 'Unrelated facets sharing a collapsed kind do not connect');
  assert(!after.claims.has('separate'));
  assert.deepEqual([...facetReachability(scene, 'a/isolated', reachabilityOrder).facets], ['a/isolated'],
    'Perspective dependencies do not connect facets');
});

test('facet paths ignore unavailable endpoints and require a Facet selection', () => {
  const scene = reachabilityFixture();
  const focus = facetReachability(scene, 'a/main', reachabilityOrder);
  for (const id of ['a', groupId('a', 'kind'), 'a/main/x', 'missing']) assert.equal(facetReachability(scene, id, reachabilityOrder), null);
  ingest(scene, { nodes: [], claims: [{ id: 'unavailable', source: 'a/main', target: 'missing', predicate: 'implements' }] });
  assert.deepEqual(facetReachability(scene, 'a/main', reachabilityOrder), focus);
});

test('selected connections retain only qualifying claims and are independent of overview disclosure', () => {
  const scene = reachabilityFixture();
  scene.hiddenPerspectives = ['i']; scene.expanded = [];
  const before = structuredClone(scene);
  const reachability = facetReachability(scene, 'a/main', reachabilityOrder);
  const focused = connectionScene(scene, reachability);
  const layout = layoutConnections(focused, reachabilityOrder, reachability);
  assert.deepEqual(layout.nodes.filter(node => node.node_kind === 'facet').map(node => node.id).sort(), [...reachability.facets].sort());
  const edges = projectEdges(focused);
  assert(!edges.some(edge => edge.category === 'dependency'));
  assert(!edges.some(edge => edge.claims.some(claim => ['cycle', 'component-peer', 'peer-leak'].includes(claim.id))));
  assert.deepEqual(edges.flatMap(edge => edge.claims.map(claim => claim.id)).sort(), [...reachability.claims].filter(id => id !== 'inner').sort());
  assert.deepEqual(scene, before, 'Projection cannot mutate overview disclosure, filters, or captured claims');
});

test('direct selections reveal one link, indirect selections reveal every eligible route, and deselection cuts one facet', () => {
  const scene = reachabilityFixture(), root = 'a/main';
  ingest(scene, { nodes: [], claims: [
    { id: 'other-route', source: 'c/peercomponent', target: 'i/boundary', predicate: 'uses' },
    { id: 'direct-state', source: 'a/main', target: 's/store', predicate: 'uses' },
  ] });
  const reach = facetReachability(scene, root, reachabilityOrder);
  const toggle = id => { scene.revealedPaths = toggleFacetPaths(scene.revealedPaths, root, id, reach.predecessors); };
  const layout = layoutConnections(connectionScene(scene, reach), reachabilityOrder, reach);
  const claims = () => revealedEdges(layout, scene.revealedPaths).flatMap(edge => edge.claims.map(claim => claim.id)).sort();
  assert.deepEqual(claims(), []);
  toggle('unreachable');
  assert.deepEqual(claims(), []);
  toggle('s/store');
  assert.deepEqual(claims(), ['direct-state']);
  toggle('s/store');
  toggle('i/boundary');
  assert.deepEqual(claims(), ['component', 'interface', 'other-route', 'peercomponent', 'root-peer']);
  toggle('i/boundary');
  assert.deepEqual(claims(), ['component', 'peercomponent', 'root-peer']);
  assert(new Map(scene.revealedPaths).has('c/component'));
  toggle('c/component');
  assert.deepEqual(claims(), ['peercomponent', 'root-peer']);
  toggle('v/check');
  assert.deepEqual(claims(), ['check', 'component', 'direct-state', 'interface', 'other-route', 'peercomponent', 'root-peer', 'state']);
  toggle('i/boundary');
  assert(new Map(scene.revealedPaths).has('s/store'));
  assert.deepEqual(claims(), ['check', 'component', 'direct-state', 'peercomponent', 'root-peer']);
  toggle(root);
  assert.deepEqual(claims(), ['check', 'component', 'direct-state', 'domain', 'peercomponent', 'root-peer']);
  const neighborsRevealed = structuredClone(scene.revealedPaths);
  toggle(root);
  assert.deepEqual(scene.revealedPaths, neighborsRevealed);
  assert.deepEqual(createScene(returnScene(scene)).revealedPaths, scene.revealedPaths);
});

test('selected connections stack every available Perspective in configured order and retain empty bands', () => {
  const scene = reachabilityFixture();
  const reachability = facetReachability(scene, 'a/isolated', reachabilityOrder);
  const layout = layoutConnections(connectionScene(scene, reachability), reachabilityOrder, reachability);
  assert.deepEqual(layout.frames.map(frame => frame.id), reachabilityOrder);
  assert.equal(layout.frames.filter(frame => frame.count === 0).length, 5);
  assert(layout.frames.every((frame, i) => !i || frame.y > layout.frames[i - 1].y + layout.frames[i - 1].height));
  assert.deepEqual(layoutConnections(scene, reachabilityOrder, null).nodes, []);
});

test('facet cards preserve original claim directions and stay inside their Perspective bands', () => {
  const scene = fixture();
  const reachability = facetReachability(scene, 'a/f', ['a', 'b']);
  const focused = connectionScene(scene, reachability);
  const layout = layoutConnections(focused, ['a', 'b'], reachability);
  assert(!layout.boxes.has('a/f/x')); assert(!layout.boxes.has('b/f/x'));
  for (const id of ['forward', 'backward', 'facet']) {
    const edge = projectEdges(focused).find(edge => edge.claims.some(claim => claim.id === id));
    const expected = id === 'backward' ? ['b/f', 'a/f'] : ['a/f', 'b/f'];
    assert.deepEqual([edge.source, edge.target], expected);
    assert.equal(edge.category, id === 'facet' ? 'claim' : 'summary');
  }
  for (const node of layout.nodes.filter(node => node.node_kind !== 'perspective')) {
    const box = layout.boxes.get(node.id), frame = layout.frames[box.band];
    assert(box.x >= frame.x && box.x + box.width <= frame.x + frame.width);
    assert(box.y > frame.y && box.y + box.height < frame.y + frame.height);
  }
  assert.deepEqual(scene.expanded, []);
});

test('cross-cutting paths connect skipped bands directly and separate parallel predicates', () => {
  const scene = reachabilityFixture();
  ingest(scene, { nodes: [], claims: [
    ['local-second', 'a/main', 'a/third'], ['skip-state', 'a/main', 's/store'],
    ['skip-check', 'a/peer', 'v/check'],
    ...Array.from({ length: 6 }, (_, i) => [`parallel-${i}`, 'a/main', 'c/component']),
  ].map(([id, source, target]) => ({ id, source, target, predicate: id })) });
  const reached = facetReachability(scene, 'a/main', reachabilityOrder);
  const layout = layoutConnections(connectionScene(scene, reached), reachabilityOrder, reached);
  const routed = layout.edges.map(edge => ({ edge,
    geometry: forceGeometry(layout.boxes.get(edge.source), layout.boxes.get(edge.target), layout.routes.get(edge.id)) }));
  const skipped = routed.find(item => item.edge.predicate === 'skip-state');
  const bounds = skipped.geometry.bounds;
  assert(bounds.x + bounds.width < layout.frames[0].width);
  assert.match(skipped.geometry.path, /^M[^Q]+Q/);
  const parallel = routed.filter(item => item.edge.source === 'a/main' && item.edge.target === 'c/component');
  assert(parallel.length > 5);
  assert.equal(new Set(parallel.map(item => item.geometry.path)).size, parallel.length,
    'High lane counts must not merge distinct predicates into a clamped offset');
  assert.deepEqual(layout.edges.flatMap(edge => edge.claims.map(claim => claim.id)).sort(),
    [...reached.claims].filter(id => id !== 'inner').sort());
});

function designFixture(version = '0.1.0') {
  const scene = createScene();
  const kinds = {
    purpose: 'domain:purpose-and-scope', capability: 'domain:required-capabilities', role: 'domain:domain-participants',
    rule: 'domain:domain-rules', context: 'architecture:system-context',
    owner: 'architecture:architectural-participants', nested: 'architecture:architectural-participants',
    peer: 'architecture:architectural-participants', isolated: 'architecture:architectural-participants',
    runtime: 'architecture:runtime-units', component: 'subsystem-design:components',
    nestedComponent: 'subsystem-design:components', peerComponent: 'subsystem-design:components', orphan: 'subsystem-design:components',
    work: 'subsystem-design:local-capabilities', peerWork: 'subsystem-design:local-capabilities',
    config: 'subsystem-design:configuration-controls', state: 'state-management:state-elements',
    boundary: 'subsystem-interfaces:interfaces', exchange: 'subsystem-interfaces:exchanges',
    check: 'verification:checking-capabilities',
  };
  const nodes = [...new Set(Object.values(kinds).map(kind => kind.split(':')[0]))].map(id => ({
    id, node_kind: 'perspective', label: id, area_id: `area:${id}`, version,
  }));
  for (const [id, kind] of Object.entries(kinds)) nodes.push(
    { id, label: id, node_kind: 'facet', facet_kind: kind, owner: kind.split(':')[0] },
    { id: `${id}/aspect`, label: `${id} detail`, node_kind: 'aspect', owner: id, aspect_kind: `${kind}:detail` });
  const link = (id, source, predicate, target) => ({ id, source: `${source}/aspect`, target: `${target}/aspect`, predicate });
  ingest(scene, { nodes, provenance: { modeler: { id: 'compact', revision: Number(version.split('.')[1]) } }, claims: [
    link('assignment', 'owner', 'architecture:allocates-capability', 'capability'),
    link('nesting', 'nested', 'architecture:part-of-participant', 'owner'),
    link('component-owner', 'component', 'subsystem-design:belongs-to-participant', 'owner'),
    link('nested-owner', 'nestedComponent', 'subsystem-design:belongs-to-participant', 'nested'),
    link('peer-owner', 'peerComponent', 'subsystem-design:belongs-to-participant', 'peer'),
    link('offering', 'work', 'subsystem-design:offered-by-component', 'component'),
    link('peer-offering', 'peerWork', 'subsystem-design:offered-by-component', 'peerComponent'),
    link('state-use', 'work', 'subsystem-design:uses-state', 'state'),
    link('peer-state-use', 'peerWork', 'subsystem-design:uses-state', 'state'),
    link('setting', 'config', 'subsystem-design:used-by-component', 'component'),
    link('hosting', 'runtime', 'architecture:hosts-participant', 'owner'),
    link('provider', 'boundary', 'subsystem-interfaces:binds-provider', 'owner'),
    link('consumer', 'boundary', 'subsystem-interfaces:binds-consumer', 'peer'),
    link('crossing', 'exchange', 'subsystem-interfaces:uses-interface', 'boundary'),
    link('participation', 'work', 'subsystem-design:participates-in-exchange', 'exchange'),
  ] });
  if (version !== '0.1.0') {
    for (const id of ['offering', 'peer-offering']) {
      const claim = scene.claims[id];
      [claim.source, claim.target] = [claim.target, claim.source];
      claim.predicate = 'subsystem-design:offers-capability';
    }
  }
  return scene;
}

for (const version of ['0.1.0', '0.2.0', '0.3.0', '0.4.0', '0.5.0', '0.5.1']) test(`Domain keeps every Compact ${version} kind available while steps select only their subjects and claims`, () => {
  const scene = designFixture(version);
  scene.designView = 'domain';
  const definitionOrder = ['domain:purpose-and-scope', 'domain:intentions', 'domain:domain-concepts',
    'domain:domain-participants', 'domain:required-capabilities', 'domain:domain-rules'];
  ingest(scene, { nodes: [], facet_kinds: definitionOrder.map(id =>
    ({ id, perspective: 'domain', label: id.split(':')[1], aspects: [] })), claims: [
    { id: 'provides', source: 'role/aspect', predicate: 'domain:provides-capability', target: 'capability/aspect' },
  ] });
  const all = designSelection(scene);
  assert.deepEqual(all.facets, new Set(['purpose']));
  assert.deepEqual(all.claims, new Set());
  assert.equal(all.available, 4);
  assert.deepEqual(all.choices.map(kind => kind.id), definitionOrder);
  assert.deepEqual(Object.fromEntries(all.choices.map(kind => [kind.id, kind.count])), {
    'domain:purpose-and-scope': 1, 'domain:domain-participants': 1, 'domain:domain-rules': 1,
    'domain:required-capabilities': 1, 'domain:intentions': 0, 'domain:domain-concepts': 0,
  });
  assert.deepEqual(all.kinds, new Set(['domain:purpose-and-scope']));
  assert.equal(readingStepCustomized(scene, all), false);
  ingest(scene, { nodes: [
    { id: 'aim', node_kind: 'facet', facet_kind: 'domain:intentions', owner: 'domain' },
    { id: 'concept', node_kind: 'facet', facet_kind: 'domain:domain-concepts', owner: 'domain' },
    { id: 'extra', node_kind: 'facet', facet_kind: 'domain:unlisted', owner: 'domain' },
  ] });
  assert.deepEqual(designKindChoices(scene).map(kind => kind.id), [...definitionOrder, 'domain:unlisted']);
  for (const [step, facets] of [
    ['concepts', ['purpose', 'concept']],
    ['participants', ['purpose', 'concept', 'role']],
    ['capabilities', ['purpose', 'role', 'capability']],
    ['intentions', ['purpose', 'role', 'aim']],
    ['rules', ['purpose', 'role', 'aim', 'rule']],
  ]) {
    scene.readingSteps.domain = step;
    const selected = designSelection(scene);
    assert.deepEqual(selected.facets, new Set(facets));
    assert.deepEqual(selected.claims, new Set(step === 'capabilities' ? ['provides'] : []));
    assert.equal(readingStepCustomized(scene, selected), false);
    assert.equal(selected.choices.length, 7, 'Changing questions never removes available kinds');
  }
  scene.designOptions.facetKinds = ['domain:domain-participants', 'architecture:architectural-participants'];
  assert.deepEqual(designSelection(scene).facets, new Set(['role']));
  assert.equal(readingStepCustomized(scene, designSelection(scene)), true);
  assert.equal(designSelection(scene).claims.size, 0);
  scene.designOptions.facetKinds = [];
  assert.equal(designSelection(scene).facets.size, 0);
  assert.equal(readingStepCustomized(scene, designSelection(scene)), true);
  scene.designOptions.facetKinds = ['domain:unlisted'];
  assert.deepEqual(designSelection(scene).facets, new Set(['extra']));
  scene.designOptions = {};
  assert.deepEqual(designSelection(scene).facets, new Set(['purpose', 'role', 'aim', 'rule']));
});

test('subject links choose a matching reading step without changing saved filters or crossing view boundaries', () => {
  const scene = designFixture();
  for (const [mode, id, expected] of [
    ['domain', 'rule', 'rules'], ['high-level', 'runtime', 'runtime'],
    ['low-level', 'work', 'local-capabilities'], ['low-level', 'state/aspect', 'state'],
  ]) {
    scene.designView = mode;
    assert.equal(readingStepForSubject(scene, id).id, expected);
  }
  scene.readingSteps['low-level'] = 'configuration';
  assert.equal(readingStepForSubject(scene, 'work').id, 'configuration', 'A visible subject keeps the active step');
  scene.readingSteps['low-level'] = 'components';
  scene.designStates['low-level:local-capabilities'] = { options: { facetKinds: [] } };
  assert.equal(readingStepForSubject(scene, 'work').id, 'exchanges', 'A hidden kind stays hidden in the saved step');
  for (const step of ['exchanges', 'state', 'configuration']) scene.designStates[`low-level:${step}`] = { options: { facetKinds: [] } };
  const before = JSON.stringify(returnScene(scene));
  assert.equal(readingStepForSubject(scene, 'work'), null, 'No step overrides an explicit empty selection');
  assert.equal(readingStepForSubject(scene, 'rule'), null, 'Domain subjects are outside Low-level design');
  assert.equal(readingStepForSubject(scene, 'missing'), null);
  assert.equal(readingStepForSubject(scene, 'subsystem-design'), null, 'Containers have no Facet kind');
  assert.equal(JSON.stringify(returnScene(scene)), before);
  scene.designView = 'domain'; scene.readingSteps.domain = 'rules'; scene.designOptions = { facetKinds: [] };
  assert.equal(readingStepForSubject(scene, 'rule'), null, 'The active step keeps its unsaved kind choices');
});

test('Domain customization compares available kinds, including empty kinds, independently of missing definitions', () => {
  const scene = createScene({ designView: 'domain', readingSteps: { domain: 'concepts' } });
  const selection = { choices: [{ id: 'domain:purpose-and-scope' }], kinds: new Set(['domain:purpose-and-scope']) };
  assert.equal(readingStepCustomized(scene, selection), false);
  selection.choices.push({ id: 'domain:domain-concepts', count: 0 });
  assert.equal(readingStepCustomized(scene, selection), true);
});

test('Domain step guidance distinguishes visible subjects, hidden primary kinds, and undiscovered facets', () => {
  const scene = createScene({ designView: 'domain' });
  const purpose = 'domain:purpose-and-scope', intention = 'domain:intentions';
  const selection = { choices: [{ id: purpose, count: 1 }, { id: intention, count: 1 }], kinds: new Set([purpose]) };
  assert.equal(readingStepGuidance(scene, selection), '');
  scene.readingSteps.domain = 'intentions';
  assert.match(readingStepGuidance(scene, selection), /primary kind for this step is hidden/);
  selection.kinds.add(intention);
  assert.equal(readingStepGuidance(scene, selection), '');
  selection.choices[0].count = 0;
  assert.equal(readingStepGuidance(scene, selection), '');
  selection.choices[1].count = 0;
  assert.equal(readingStepGuidance(scene, selection), 'No topics of this step’s primary type have been discovered.');
  selection.choices.pop();
  assert.equal(readingStepGuidance(scene, selection), 'No topics of this step’s primary type have been discovered.');
});

test('ingesting perspectives updates Domain and design availability independently', () => {
  const scene = createScene();
  const domain = { id: 'domain', node_kind: 'perspective', area_id: 'area:domain', version: '0.2.0' };
  ingest(scene, { provenance: { modeler: { id: 'compact' } }, nodes: [] });
  assert.match(scene.viewAvailability.domain, /Domain is unavailable/);
  ingest(scene, { nodes: [domain] });
  const reasons = scene.viewAvailability;
  assert(designSelection(scene, 'domain'));
  assert.equal(designSelection(scene, 'high-level'), null);
  assert.match(reasons['high-level'], /Architecture is unavailable/);
  assert.equal(scene.viewAvailability, reasons);
  ingest(scene, { nodes: [{ id: 'architecture', node_kind: 'perspective', area_id: 'area:architecture', version: '9.0.0' }] });
  assert.equal(scene.viewAvailability.domain, null);
  assert.match(scene.viewAvailability['low-level'], /Architecture versions .*0\.8\.0, or 0\.9\.0/);
  ingest(scene, { nodes: [{ ...domain, version: '9.0.0' }] });
  assert.match(scene.viewAvailability.domain, /Domain versions/);
  assert.equal(designSelection(scene, 'domain'), null);
  ingest(scene, { provenance: { modeler: { id: 'detailed' } }, nodes: [] });
  assert.match(scene.viewAvailability.domain, /require a graph created with the Compact modeler/);
});

test('Compact enables each guided view only for its supported area releases', () => {
  const scene = designFixture('0.5.1');
  const versions = { domain: '0.6.0', architecture: '0.5.2', 'subsystem-design': '0.5.2',
    'subsystem-interfaces': '0.5.2', 'state-management': '0.5.2', verification: '0.6.1' };
  ingest(scene, { nodes: Object.entries(versions).map(([id, version]) => ({ ...scene.nodes[id], version })) });
  assert.deepEqual(Object.values(scene.viewAvailability), [null, null, null, null]);
  assert.equal(offeredCapabilityRelation(scene).predicate, 'subsystem-design:offers-capability');
  const current = { domain: '0.7.0', architecture: '0.6.0', 'subsystem-design': '0.5.3',
    'subsystem-interfaces': '0.5.3', 'state-management': '0.5.3', verification: '0.6.2' };
  ingest(scene, { nodes: Object.entries(current).map(([id, version]) => ({ ...scene.nodes[id], version })) });
  assert.deepEqual(Object.values(scene.viewAvailability), [null, null, null, null]);
  assert.equal(offeredCapabilityRelation(scene).predicate, 'subsystem-design:offers-capability');
  const revision10 = { domain: '0.7.1', architecture: '0.7.0', 'subsystem-design': '0.6.0',
    'subsystem-interfaces': '0.6.0', 'state-management': '0.5.4', verification: '0.7.0' };
  const revision11 = { domain: '0.8.0', architecture: '0.8.0', 'subsystem-design': '0.7.0',
    'subsystem-interfaces': '0.7.0', 'state-management': '0.6.0', verification: '0.7.1' };
  const revision14 = { domain: '0.9.0', architecture: '0.9.0', 'subsystem-design': '0.8.0',
    'subsystem-interfaces': '0.8.0', 'state-management': '0.7.0', verification: '0.8.0' };
  for (const releases of [revision10, revision11, revision14]) {
    ingest(scene, { nodes: Object.entries(releases).map(([id, version]) => ({ ...scene.nodes[id], version })) });
    assert.deepEqual(Object.values(scene.viewAvailability), [null, null, null, null]);
    assert.equal(offeredCapabilityRelation(scene).predicate, 'subsystem-design:offers-capability');
  }
  ingest(scene, { nodes: [{ ...scene.nodes['subsystem-design'], version: '9.0.0' }] });
  assert(scene.viewAvailability['high-level'] && scene.viewAvailability['low-level']);
  assert.equal(scene.viewAvailability.domain, null);
  ingest(scene, { nodes: [{ ...scene.nodes.domain, version: '0.5.2' }, { ...scene.nodes.verification, version: '0.5.2' }] });
  assert(scene.viewAvailability.domain && scene.viewAvailability.verification);
});

test('Concepts reading guidance appears only for a visible concept dependency', () => {
  const scene = createScene({ designView: 'domain', readingSteps: { domain: 'concepts' } });
  const nodes = [{ id: 'domain', node_kind: 'perspective', area_id: 'area:domain', version: '0.6.0' }];
  for (const id of ['reservation', 'room', 'notice']) nodes.push(
    { id, node_kind: 'facet', facet_kind: 'domain:domain-concepts', owner: 'domain' },
    { id: `${id}/definition`, node_kind: 'aspect', owner: id, aspect_kind: 'domain:domain-concepts:concept-definition' });
  ingest(scene, { provenance: { modeler: { id: 'compact' } }, nodes });
  assert.equal(readingStepGuidance(scene, designSelection(scene)), '');
  ingest(scene, { nodes: [], claims: [{ id: 'booked-room', source: 'reservation/definition', predicate: 'domain:builds-upon', target: 'room/definition' }] });
  const selected = designSelection(scene);
  assert.deepEqual(selected.facets, new Set(['reservation', 'room', 'notice']));
  assert.deepEqual([...selected.claims], ['booked-room']);
  assert.match(readingStepGuidance(scene, selected), /from a concept to one that helps define it/);
  scene.designOptions.facetKinds = [];
  assert.match(readingStepGuidance(scene, designSelection(scene)), /primary kind for this step is hidden/);
});

test('Verification shows checking capabilities first and only connects their recorded intended targets', () => {
  const scene = designFixture('0.5.1');
  scene.designView = 'verification';
  assert.match(scene.viewAvailability.verification, /0\.6\.0/);
  ingest(scene, { nodes: [{ ...scene.nodes.verification, version: '0.6.0' }], claims: [
    { id: 'target', source: 'check/aspect', target: 'owner/aspect', predicate: 'verification:targets-for-testing' },
    { id: 'state-target', source: 'check/aspect', target: 'state/aspect', predicate: 'verification:targets-for-testing' },
  ] });
  assert.equal(scene.viewAvailability.verification, null);
  const initial = designSelection(scene);
  assert.deepEqual([...initial.facets], ['check']);
  assert.deepEqual([...initial.claims], []);
  assert.deepEqual([...initial.testTargets.get('check')], ['owner']);
  assert.deepEqual(new Set(initial.choices.map(kind => kind.perspective.area_id)),
    new Set(['area:verification', 'area:domain', 'area:architecture', 'area:subsystem-design', 'area:subsystem-interfaces']));
  assert(!initial.choices.some(kind => kind.id === 'domain:purpose-and-scope'));
  assert.equal(kindSelectionCustomized(initial, MAP_VIEWS.verification.defaultKinds), false);
  scene.designOptions.facetKinds = initial.choices.map(kind => kind.id);
  assert.deepEqual([...designSelection(scene).claims], ['target']);
  const restored = createScene({ designStates: { verification: { options: scene.designOptions } } });
  assert.deepEqual(restored.designStates.verification.options, scene.designOptions);
  assert.equal(kindSelectionCustomized(designSelection(scene), MAP_VIEWS.verification.defaultKinds), true);
});

test('Verification subject navigation reveals eligible kinds and preserves the other choices', () => {
  const scene = designFixture('0.5.1');
  const participant = 'architecture:architectural-participants';
  scene.designView = 'verification';
  assert.equal(designKindsForSubject(scene, 'owner'), null, 'An unsupported Verification release cannot reveal a target');
  ingest(scene, { nodes: [{ ...scene.nodes.verification, version: '0.6.0' }] });
  for (const id of ['owner', 'owner/aspect']) {
    assert.deepEqual([...designKindsForSubject(scene, id)], ['verification:checking-capabilities', participant]);
  }
  scene.designOptions.facetKinds = ['domain:required-capabilities'];
  assert.deepEqual([...designKindsForSubject(scene, 'owner')], ['domain:required-capabilities', participant]);
  for (const id of ['state', 'purpose', 'missing', 'architecture']) assert.equal(designKindsForSubject(scene, id), null);
  scene.designView = 'high-level';
  assert.equal(designKindsForSubject(scene, 'owner'), null, 'Reading-step navigation keeps its existing filter policy');
});

test('high-level responsibilities retain disconnected participants without sampling', () => {
  const scene = designFixture(); scene.readingSteps['high-level'] = 'responsibilities';
  const selected = designSelection(scene, 'high-level');
  assert.deepEqual([...selected.facets].sort(), ['capability', 'isolated', 'nested', 'owner', 'peer']);
  assert.deepEqual([...selected.claims].sort(), ['assignment', 'nesting']);
  assert(!selected.facets.has('component'));
  assert.deepEqual(scene.nodes.component.owner, 'subsystem-design');
});

for (const version of ['0.1.0', '0.2.0', '0.3.0', '0.4.0', '0.5.0', '0.5.1']) test(`design reading steps connect the intended Compact ${version} subjects`, () => {
  const scene = designFixture(version);
  ingest(scene, { nodes: [], claims: [
    { id: 'pursuit', source: 'context/aspect', predicate: 'architecture:serves-pursuit', target: 'purpose/aspect' },
    { id: 'context-role', source: 'owner/aspect', predicate: 'architecture:participates-in-context', target: 'context/aspect' },
    { id: 'qualification', source: 'config/aspect', predicate: 'subsystem-design:qualifies-capability', target: 'work/aspect' },
  ] });
  const participants = ['owner', 'nested', 'peer', 'isolated'];
  const components = ['component', 'nestedComponent', 'peerComponent', 'orphan'];
  const cases = {
    'high-level': [
      ['context', ['purpose', 'context'], ['pursuit'], 'context'],
      ['participants', ['context', ...participants], ['nesting', 'context-role'], 'owner'],
      ['responsibilities', [...participants, 'capability'], ['nesting', 'assignment'], 'capability'],
      ['interfaces', [...participants, 'boundary'], ['nesting', 'provider', 'consumer'], 'boundary'],
      ['exchanges', ['boundary', 'exchange'], ['crossing'], 'exchange'],
      ['runtime', [...participants, 'runtime'], ['nesting', 'hosting'], 'runtime'],
    ],
    'low-level': [
      ['components', [...participants, ...components], ['nesting', 'component-owner', 'nested-owner', 'peer-owner'], 'component'],
      ['local-capabilities', [...components, 'work', 'peerWork'], ['offering', 'peer-offering'], 'work'],
      ['exchanges', ['work', 'peerWork', 'exchange'], ['participation'], 'exchange'],
      ['state', ['work', 'peerWork', 'state'], ['state-use', 'peer-state-use'], 'state'],
      ['configuration', ['work', 'peerWork', 'config'], ['qualification'], 'config'],
    ],
  };
  for (const [mode, steps] of Object.entries(cases)) {
    scene.designView = mode;
    const choices = designKindChoices(scene);
    assert.deepEqual(READING_STEPS[mode].map(step => step.id), steps.map(([id]) => id));
    for (const [id, facets, claims, primary] of steps) {
      scene.readingSteps[mode] = id;
      const selection = designSelection(scene);
      assert.deepEqual(selection.facets, new Set(facets), `${mode}:${id} subjects`);
      assert.deepEqual(selection.claims, new Set(claims), `${mode}:${id} original claims`);
      assert.deepEqual(selection.choices, choices, 'Step changes keep every available kind');
      assert.equal(readingStep(scene).primaryKind, scene.nodes[primary].facet_kind);
      assert.equal(readingStepCustomized(scene, selection), false);
    }
  }
});

for (const mode of ['high-level', 'low-level']) test(`${mode} retains empty kind definitions and explains missing or hidden primary facets`, () => {
  const scene = designFixture(); scene.designView = mode;
  const step = mode === 'high-level' ? 'runtime' : 'configuration';
  const subject = mode === 'high-level' ? 'runtime' : 'config';
  const primary = scene.nodes[subject].facet_kind;
  scene.readingSteps[mode] = step;
  delete scene.nodes[subject]; delete scene.nodes[`${subject}/aspect`];
  const selection = designSelection(scene);
  assert.equal(selection.choices.find(kind => kind.id === primary).count, 0);
  assert.equal(readingStepCustomized(scene, selection), false);
  assert.match(readingStepGuidance(scene, selection), /No topics of this step’s primary type/);
  scene.designOptions.facetKinds = [...selection.kinds].filter(kind => kind !== primary);
  assert.equal(readingStepCustomized(scene, designSelection(scene)), true);
  assert.match(readingStepGuidance(scene, designSelection(scene)), /primary kind for this step is hidden/);
});

for (const version of ['0.1.0', '0.2.0', '0.3.0', '0.4.0', '0.5.0', '0.5.1']) test(`low-level design includes all four Perspectives and preserves Compact ${version} claim directions`, () => {
  const scene = designFixture(version);
  scene.designOptions.facetKinds = designKindChoices(scene, 'low-level').map(kind => kind.id);
  const selected = designSelection(scene, 'low-level');
  const included = ['owner', 'nested', 'component', 'nestedComponent', 'work', 'state', 'boundary', 'exchange',
    'peer', 'peerWork', 'peerComponent', 'isolated', 'orphan', 'config', 'runtime', 'context'];
  assert.deepEqual([...selected.facets].sort(), included.sort());
  for (const id of ['capability', 'check', 'purpose', 'role', 'rule']) assert(!selected.facets.has(id), id);
  assert.equal(selected.available, included.length);
  assert(selected.claims.has('offering')); assert(selected.claims.has('crossing')); assert(selected.claims.has('peer-state-use'));
  assert.equal(scene.claims.offering.source, version !== '0.1.0' ? 'component/aspect' : 'work/aspect');
  assert.equal(scene.claims.offering.target, version !== '0.1.0' ? 'work/aspect' : 'component/aspect');
  delete scene.claims['component-owner'];
  scene.hiddenPerspectives = ['subsystem-design']; scene.expanded = [];
  assert.deepEqual(designSelection(scene, 'low-level').facets, selected.facets);
});

test('legacy high-level detail choices remain usable', () => {
  const scene = designFixture();
  scene.designOptions = createScene({ designView: 'high-level',
    designOptions: { domain: true, interfaces: true, runtime: true } }).designOptions;
  const high = designSelection(scene, 'high-level');
  for (const id of ['role', 'rule', 'boundary', 'exchange', 'runtime']) assert(high.facets.has(id), id);
  const low = designSelection(scene, 'low-level');
  assert(!low.facets.has('config')); assert(low.facets.has('runtime'));
});

test('guided views require a supported model while missing ownership does not hide low-level subjects', () => {
  const scene = designFixture();
  assert.equal(designSelection(scene, 'explore'), null);
  delete scene.claims['component-owner'];
  assert(designSelection(scene, 'low-level').facets.has('component'));
  ingest(scene, { provenance: { modeler: { id: 'detailed' } }, nodes: [] });
  assert.match(scene.viewAvailability['high-level'], /Compact/);
  assert.equal(designSelection(scene, 'high-level'), null);
  ingest(scene, { provenance: { modeler: { id: 'compact' } }, nodes: [{ ...scene.nodes.architecture, version: '9.0.0' }] });
  assert.equal(designSelection(scene, 'low-level'), null);
});

for (const mode of ['high-level', 'low-level']) test(`${mode} kind choices select complete inventories and filter incident claims`, () => {
  const scene = designFixture(); scene.designView = mode;
  const choices = designKindChoices(scene);
  assert.equal(choices.find(kind => kind.id === 'architecture:architectural-participants').count, 4);
  const areas = [...new Set(choices.map(kind => kind.perspective.area_id))].sort();
  assert.deepEqual(areas, (mode === 'high-level'
    ? ['area:domain', 'area:architecture', 'area:subsystem-interfaces']
    : ['area:architecture', 'area:subsystem-design', 'area:subsystem-interfaces', 'area:state-management']).sort());
  scene.designOptions.facetKinds = ['architecture:architectural-participants'];
  let selected = designSelection(scene);
  assert.deepEqual([...selected.facets].sort(), ['isolated', 'nested', 'owner', 'peer']);
  assert.deepEqual([...selected.claims], ['nesting']);
  scene.designOptions.facetKinds = ['subsystem-interfaces:exchanges', 'verification:checking-capabilities'];
  selected = designSelection(scene);
  assert.deepEqual([...selected.facets], ['exchange']); assert.equal(selected.claims.size, 0);
  scene.designOptions.facetKinds = [];
  selected = designSelection(scene);
  assert.equal(selected.facets.size, 0); assert.equal(selected.nodes.size, 0);
  scene.designOptions.facetKinds = choices.map(kind => kind.id);
  selected = designSelection(scene);
  assert.equal(selected.facets.size, selected.available);
});

for (const mode of ['high-level', 'low-level']) test(`${mode} force layout preserves subjects and claims without frames, overlap, or nondeterministic placement`, () => {
  const scene = designFixture(); scene.designView = mode;
  scene.readingSteps['high-level'] = 'participants';
  const selection = designSelection(scene), projected = connectionScene(scene, selection);
  const layout = layoutDesign(projected, selection);
  assert.equal(layout.force, true); assert.equal(layout.frames.length, 0);
  assert(layout.nodes.every(node => node.node_kind !== 'perspective'));
  assert.equal(layout.nodes.filter(node => node.node_kind === 'facet').length, selection.facets.size);
  assert(!layout.boxes.has('owner/aspect'));
  assert.deepEqual([...layout.boxes], [...layoutDesign(projected, selection).boxes]);
  const cards = layout.nodes.filter(node => node.node_kind === 'facet').map(node => layout.boxes.get(node.id));
  for (const [i, a] of cards.entries()) for (const b of cards.slice(i + 1)) {
    assert(a.x + a.width <= b.x || b.x + b.width <= a.x || a.y + a.height <= b.y || b.y + b.height <= a.y);
  }
  for (const edge of layout.edges) {
    const geometry = forceGeometry(layout.boxes.get(edge.source), layout.boxes.get(edge.target), layout.routes.get(edge.id));
    assert(!/NaN|undefined|Infinity/.test(geometry.path));
  }
  const nodes = Array.from({ length: 80 }, (_, i) => ({ id: `n${i}`, width: 360, height: i % 3 ? 84 : 324 }));
  const links = nodes.slice(1, 65).map(node => ({ source: 'n0', target: node.id }));
  const positions = forcePositions(nodes, links);
  assert.deepEqual(positions, forcePositions([...nodes].reverse(), [...links].reverse()));
  assert.equal(positions.size, nodes.length);
  const width = Math.max(...[...positions.values()].map(box => box.x + box.width));
  const height = Math.max(...[...positions.values()].map(box => box.y + box.height));
  assert(width > height, 'A crowded component should use the landscape canvas rather than stack below collisions');
  for (const a of positions.values()) for (const b of positions.values()) if (a.id < b.id) {
    assert(a.x + a.width <= b.x || b.x + b.width <= a.x || a.y + a.height <= b.y || b.y + b.height <= a.y);
  }
  assert.equal(forcePositions([], []).size, 0);
});

test('guided paths branch in both directions without changing direction at a shared box', () => {
  const arrows = [
    ['incoming', 'origin', 'selected'], ['outgoing', 'selected', 'middle'], ['parallel', 'selected', 'middle'],
    ['later', 'middle', 'end'], ['branch', 'selected', 'other'], ['rejoin', 'other', 'end'],
    ['cycle', 'end', 'middle'], ['sibling', 'sibling', 'middle'], ['offshoot', 'origin', 'offshoot'],
    ['bypass', 'origin', 'end'],
  ].map(([id, source, target]) => ({ id, source, target }));
  const boxes = new Map(['origin', 'selected', 'middle', 'other', 'end', 'sibling', 'offshoot', 'isolated']
    .map(id => [id, { facet: id }]));
  const layout = { guided: true, boxes, edges: arrows };
  const focus = id => selectionEmphasis(layout, { type: 'node', id });
  assert.deepEqual(focus('selected'), {
    nodes: new Set(['selected', 'origin', 'middle', 'end', 'other']),
    edges: new Set(['incoming', 'outgoing', 'parallel', 'later', 'branch', 'rejoin', 'cycle']),
  });
  assert.deepEqual(focus('isolated'), { nodes: new Set(['isolated']), edges: new Set() });
  assert.equal(selectionEmphasis(layout, null), null);
});

for (const mode of ['high-level', 'low-level']) test(`${mode} shows original interface bindings when the Interfaces kind is enabled`, () => {
  const scene = designFixture();
  scene.designView = mode;
  scene.designOptions.facetKinds = ['architecture:architectural-participants'];
  const diagram = () => {
    const selection = designSelection(scene);
    return layoutDesign(connectionScene(scene, selection), selection);
  };
  const focus = layout => selectionEmphasis(layout, { type: 'node', id: 'peer' });
  assert.deepEqual(focus(diagram()), { nodes: new Set(['peer']), edges: new Set() });
  scene.designOptions.facetKinds.push('subsystem-interfaces:interfaces');
  const layout = diagram();
  assert.deepEqual(focus(layout).nodes, new Set(['peer', 'boundary']));
  assert(layout.edges.some(edge => edge.source === 'boundary' && edge.target === 'peer'
    && edge.predicate === 'subsystem-interfaces:binds-consumer'));
});

test('force arrows retain separate paths and endpoint boundaries for parallel, opposite, and local claims', () => {
  const a = { x: 0, y: 0, width: 360, height: 84, facet: 'a' }, b = { x: 600, y: 200, width: 360, height: 84, facet: 'b' };
  const boxes = new Map([['a', a], ['b', b]]);
  const edges = [{ id: 'one', source: 'a', target: 'b' }, { id: 'two', source: 'a', target: 'b' },
    { id: 'reverse', source: 'b', target: 'a' }, { id: 'local', source: 'a', target: 'a' }];
  const routes = forceRoutes(edges, boxes);
  const paths = edges.map(edge => {
    const source = boxes.get(edge.source), target = boxes.get(edge.target);
    const geometry = forceGeometry(source, target, routes.get(edge.id));
    assert(!/NaN|Infinity|undefined/.test(geometry.path));
    const points = geometry.path.match(/-?\d+(?:\.\d+)?/g).map(Number);
    const onBoundary = (x, y, box) => x >= box.x - 1e-8 && x <= box.x + box.width + 1e-8
      && y >= box.y - 1e-8 && y <= box.y + box.height + 1e-8
      && [Math.abs(x - box.x), Math.abs(x - box.x - box.width), Math.abs(y - box.y), Math.abs(y - box.y - box.height)].some(distance => distance < 1e-8);
    assert(onBoundary(points[0], points[1], source));
    assert(onBoundary(points.at(-2), points.at(-1), target));
    return geometry.path;
  });
  assert.equal(new Set(paths).size, edges.length);
});

test('guided preferences survive return independently without saving modeler identity or captured graph records', () => {
  const scene = designFixture();
  Object.assign(scene, { designView: 'low-level', designOptions: { facetKinds: ['subsystem-design:components'] },
    designExpanded: ['component'], designViewBox: { x: 10, y: 20, width: 900, height: 600 },
    designStates: { 'high-level:context': { viewBox: null, options: { facetKinds: ['architecture:architectural-participants'] } } } });
  const saved = returnScene(scene), restored = createScene(saved);
  assert.equal(restored.designView, 'low-level');
  assert.deepEqual(restored.designViewBox, scene.designViewBox);
  assert.equal(saved.designExpanded, undefined);
  assert.deepEqual(restored.designOptions, scene.designOptions);
  assert.deepEqual(restored.designStates, scene.designStates);
  assert.equal(restored.modeler, null); assert.equal(saved.modeler, undefined);
  assert.equal(saved.viewAvailability, undefined);
  assert.match(restored.viewAvailability['low-level'], /require a graph created with the Compact modeler/);
  assert.deepEqual(restored.nodes, {});
  assert.equal(createScene({ designView: 'unknown' }).designView, 'explore');
});

test('Domain restores the active step and other steps without replacing their independent choices', () => {
  const scene = createScene({ designView: 'domain', domainStep: 'capabilities',
    designOptions: { facetKinds: ['domain:domain-participants'] },
    designStates: { 'domain:concepts': { options: { facetKinds: [] }, expanded: ['concept'],
      selected: { type: 'node', id: 'concept' }, viewBox: { x: 1, y: 2, width: 500, height: 400 } } } });
  const restored = createScene(returnScene(scene));
  assert.equal(restored.readingSteps.domain, 'capabilities');
  assert.equal(designStateKey(restored), 'domain:capabilities');
  assert.deepEqual(restored.designOptions, scene.designOptions);
  assert.deepEqual(restored.designStates, scene.designStates);
  assert.equal(designStateKey(restored, 'high-level'), 'high-level:context');
  assert.equal(createScene({ domainStep: 'unknown' }).readingSteps.domain, 'purpose');
});

test('older Domain preferences preserve explicit kinds but refit the former all-kind default', () => {
  const viewBox = { x: 1, y: 2, width: 500, height: 400 };
  const defaults = createScene({ designView: 'domain', designViewBox: viewBox, designExpanded: ['concept'],
    designStates: { domain: { options: {}, expanded: ['concept'], viewBox } } });
  assert.equal(defaults.readingSteps.domain, 'purpose');
  assert.equal(defaults.designViewBox, null);
  assert.equal(defaults.designExpanded, undefined);
  assert.equal(defaults.designStates['domain:purpose'].viewBox, null);
  const custom = createScene({ designView: 'domain', designViewBox: viewBox,
    designOptions: { facetKinds: [] }, designStates: { domain: { options: { facetKinds: ['domain:domain-rules'] }, viewBox } } });
  assert.deepEqual(custom.designOptions.facetKinds, []);
  assert.deepEqual(custom.designViewBox, viewBox);
  assert.deepEqual(custom.designStates['domain:purpose'].options.facetKinds, ['domain:domain-rules']);
});

for (const mode of ['high-level', 'low-level']) test(`${mode} migrates old filters to the first step and preserves new step state on reload`, () => {
  const first = mode === 'high-level' ? 'context' : 'components';
  const later = mode === 'high-level' ? 'exchanges' : 'state';
  const viewBox = { x: 1, y: 2, width: 500, height: 400 };
  const old = { options: { facetKinds: [], summaries: true }, viewBox, expanded: ['subject'],
    selected: { type: 'edge', id: JSON.stringify(['interface-summary', 'boundary']), viewport: 'connections' } };
  const migrated = createScene({ designView: mode, designOptions: old.options, designViewBox: viewBox, selected: old.selected,
    designStates: { [mode]: old } });
  assert.equal(migrated.readingSteps[mode], first);
  assert.deepEqual(migrated.designOptions, { facetKinds: [] });
  assert.equal(migrated.selected, null);
  assert.deepEqual(migrated.designStates[`${mode}:${first}`], { options: { facetKinds: [] }, viewBox, selected: null });
  const defaults = createScene({ designView: mode, designViewBox: viewBox, designExpanded: ['old'],
    selected: { type: 'node', id: 'old' }, designStates: { [mode]: { options: {}, viewBox } } });
  assert.equal(defaults.designViewBox, null); assert.equal(defaults.selected, null);
  assert.equal(defaults.designExpanded, undefined);
  assert.equal(defaults.designStates[`${mode}:${first}`].viewBox, null);
  const current = createScene({ designView: mode, readingSteps: { [mode]: later }, designOptions: {},
    designViewBox: viewBox, selected: { type: 'node', id: 'current' }, designStates: {
      [`${mode}:${first}`]: old, [`${mode}:${later}`]: { options: {}, viewBox, selected: { type: 'node', id: 'current' } },
    } });
  const restored = createScene(returnScene(current));
  assert.equal(designStateKey(restored), `${mode}:${later}`);
  assert.deepEqual(restored.designStates, current.designStates);
  assert.deepEqual(restored.selected, current.selected);
  assert.deepEqual(restored.designViewBox, viewBox);
  assert.equal(createScene({ readingSteps: { [mode]: 'unknown' } }).readingSteps[mode], first);
});

test('retired subsystem scopes, row layouts, pins, and predicate filters cannot restrict restored design views', () => {
  const viewBox = { x: 1, y: 2, width: 500, height: 400 };
  const restored = createScene({ designView: 'low-level', designScope: 'owner', designViewBox: viewBox,
    designExpanded: ['component'], designOptions: { runtime: true }, pinned: ['component'], predicates: ['retired'],
    explorationPredicates: ['retired'], designStates: {
      'low-level:owner': { viewBox, options: { configuration: true } },
      'low-level:components': { viewBox, options: { configuration: true } },
      'high-level:context:retired': { viewBox, options: {} },
      'high-level:': { viewBox, expanded: [], options: { layout: 'rows', facetKinds: ['architecture:architectural-participants'] }, predicates: ['retired'] },
    } });
  for (const key of ['designScope', 'pinned', 'predicates', 'explorationPredicates']) assert.equal(key in restored, false);
  assert.equal(restored.designViewBox, null); assert.equal(restored.designExpanded, undefined); assert.deepEqual(restored.designOptions, {});
  assert.deepEqual(Object.keys(restored.designStates), ['high-level:context']);
  assert.equal(restored.designStates['high-level:context'].viewBox, null);
  assert.deepEqual(restored.designStates['high-level:context'].options, { facetKinds: ['architecture:architectural-participants'] });
  assert.equal('predicates' in restored.designStates['high-level:context'], false);
  assert.equal(createScene({ designView: 'high-level', designOptions: { layout: 'rows' }, designViewBox: viewBox }).designViewBox, null);
  assert.deepEqual(createScene({ designView: 'high-level', readingSteps: { 'high-level': 'context' }, designOptions: { layout: 'force' }, designViewBox: viewBox }).designViewBox, viewBox);
});

test('classification filters match recorded fields and restrict interfaces to selected providers', () => {
  const scene = designFixture();
  scene.designView = 'high-level';
  scene.readingSteps['high-level'] = 'interfaces';
  const participant = 'architecture:architectural-participants', boundary = 'subsystem-interfaces:interfaces';
  const role = participant + ':role-and-scope', form = boundary + ':interface-definition';
  const field = (name, values) => ({ name, label: name, values });
  const definition = (kind, aspect, fields) => ({
    id: kind, label: kind, perspective: kind.split(':')[0],
    aspects: [{ id: aspect, label: aspect, required: true, classification_fields: fields }],
  });
  const interfaceNodes = (id, classifications) => [
    { ...scene.nodes.boundary, id },
    { ...scene.nodes['boundary/aspect'], id: id + '/aspect', owner: id, aspect_kind: form, classifications },
  ];
  const binding = (source, predicate, target) => ({
    id: [source, predicate, target].join('/'), source: source + '/aspect', predicate: 'subsystem-interfaces:' + predicate, target: target + '/aspect',
  });
  ingest(scene, { facet_kinds: [
    definition(participant, role, [field('classifications', ['internal', 'external dependency', 'external consumer'])]),
    definition(boundary, form, [field('interface-kind', ['API', 'callback']), field('process-locality', ['in-process', 'cross-process'])]),
  ], nodes: [
    ...['owner', 'peer', 'nested'].map((id, i) => ({ ...scene.nodes[id + '/aspect'], aspect_kind: role,
      classifications: { classifications: [['internal'], ['external dependency'], ['internal', 'external consumer']][i] } })),
    ...interfaceNodes('boundary', { 'interface-kind': ['API'], 'process-locality': ['in-process'] }),
    ...interfaceNodes('remote', { 'interface-kind': ['API'], 'process-locality': ['cross-process'] }),
    ...interfaceNodes('mixed', { 'interface-kind': ['callback'] }), ...interfaceNodes('unbound', {}),
  ], claims: [
    binding('remote', 'binds-provider', 'peer'), binding('remote', 'binds-consumer', 'owner'),
    binding('mixed', 'binds-provider', 'peer'), binding('mixed', 'binds-provider', 'nested'),
  ] });
  const select = () => designSelection(scene);
  assert.deepEqual(select().facets, new Set(['owner', 'nested', 'boundary', 'mixed']));
  assert.equal(readingStepCustomized(scene, select()), false);
  assert.equal(readingStepForSubject(scene, 'peer').id, 'participants');
  const roleId = role + '/classifications', formId = form + '/interface-kind', localityId = form + '/process-locality';
  scene.designOptions.classificationValues = { [roleId]: ['external dependency'] };
  assert.deepEqual(select().facets, new Set(['peer', 'remote', 'mixed']));
  assert.equal(readingStepCustomized(scene, select()), true);
  assert(!select().claims.has('consumer'));
  scene.designOptions.classificationValues[localityId] = [null];
  assert.deepEqual(select().facets, new Set(['peer', 'mixed']));
  scene.designOptions.classificationValues[formId] = ['API'];
  assert.deepEqual(select().facets, new Set(['peer']));
  scene.designOptions.classificationValues = { [roleId]: [] };
  assert.equal(select().facets.size, 0);
  scene.designOptions.facetKinds = [boundary];
  assert.deepEqual(select().facets, new Set(['boundary', 'mixed', 'remote', 'unbound']));
  scene.designOptions = { classificationValues: { [roleId]: [null, 'internal', 'external dependency', 'external consumer'] } };
  assert(select().facets.has('unbound'));
  assert(select().facets.has('isolated'));
});

test('card captions use declared fields in order without participant names or duplicate values', () => {
  const scene = fixture();
  const field = (name, values) => ({ name, label: name, values });
  ingest(scene, { facet_kinds: [{ id: 'kind:facet', perspective: 'a', label: 'Custom kind', aspects: [
    { id: 'custom:second', label: 'Second source heading', required: true,
      classification_fields: [field('tier', ['critical', 'shared']), field('placement', ['shared'])] },
    { id: 'custom:first', label: 'First source heading', required: true,
      classification_fields: [field('protocol', ['HTTP API'])] },
  ] }], nodes: [
    { ...scene.nodes['a/f/x'], aspect_kind: 'custom:first', classifications: { protocol: ['HTTP API'] } },
    { ...scene.nodes['a/f/x'], id: 'a/f/y', aspect_kind: 'custom:second', classifications: {
      placement: ['shared'], tier: ['critical', 'shared'],
    } },
  ] });
  assert.equal(facetClassificationLabel(scene, 'a/f'), 'Critical · Shared · HTTP API');
  assert.equal(facetClassificationLabel(scene, 'b/f'), '');
  assert.equal(facetClassificationLabel(scene, 'absent'), '');
  ingest(scene, { nodes: [{ ...scene.nodes['a/f/x'], classifications: {} }, { ...scene.nodes['a/f/y'], classifications: {} }] });
  assert.equal(facetClassificationLabel(scene, 'a/f'), '');
});
