// Browser qualification for Domain and both design inventories, path emphasis, kind choices, force layout,
// simplified inspection, keyboard access, restoration, and responsive layout.
// The captured Compact fixture uses a legacy context; only modeler identity is supplied here.
import assert from 'node:assert/strict';
import { checkGuidedCameras, checkGuidedSubjects, checkPartialDesign, checkReaderReturn } from './system_map_guided_navigation_browser.mjs';
import { checkDomainSteps, checkDesignSteps } from './system_map_domain_steps_browser.mjs';

async function checkDesignEmphasis(page, screenshot, { selection, distantBox, distantArrow, fadedBox, fadedArrow }) {
  const canvas = '#selectedConnectionsCanvas';
  const header = label => `${canvas} [aria-label="Inspect topic: ${label}"]`;
  const headerOpacity = label => page.$eval(header(label), node => Number(getComputedStyle(node.closest('.facet-controls')).opacity));
  const assertArrow = async ([source, predicate, target], bright) => {
    const opacities = await page.evaluate(({ source, predicate, target }) => {
      const { view } = window.designReview, canvas = view.connectionCanvas;
      const facetLabel = id => view.scene.nodes[canvas.layout.boxes.get(id).facet].label;
      const ids = new Set(canvas.edges.filter(edge => facetLabel(edge.source) === source && edge.predicate === predicate
        && facetLabel(edge.target) === target).map(edge => edge.id));
      return [...view.connectionSvg.querySelectorAll('[data-map-edge-id]')].filter(group => ids.has(group.dataset.mapEdgeId))
        .map(group => Number(getComputedStyle(group.querySelector('.edge-path')).opacity));
    }, { source, predicate, target });
    assert(opacities.length && opacities.every(value => bright ? value === 1 : value > 0 && value < 1),
      `Expected ${source} → ${target} (${predicate}) to be ${bright ? 'clear' : 'faded'}`);
  };
  assert.equal(await page.$(`${canvas} .muted`), null);
  await page.$eval(header(selection), node => node.focus());
  await page.keyboard.press('Enter');
  assert.equal(await headerOpacity(selection), 1);
  assert.equal(await headerOpacity(distantBox), 1);
  await assertArrow(distantArrow, true);
  await assertArrow(fadedArrow, false);
  const faded = await headerOpacity(fadedBox);
  assert(faded > 0 && faded < 1);
  await page.screenshot({ path: screenshot, fullPage: true });
  const paths = await page.evaluate(() => window.designReview.view.connectionCanvas.edgeControls.map(
    ({ path, label }) => [path.classList.contains('muted'), label.getAttribute('visibility')]));
  assert(paths.every(([muted, visibility]) => visibility === (muted ? 'hidden' : 'visible')));
  assert(await page.$eval(canvas, svg => {
    const cards = [...svg.querySelectorAll('.map-facet > rect')].map(node => node.getBoundingClientRect());
    const captions = [...svg.querySelectorAll('.edge-label[visibility="visible"] > rect')].map(node => node.getBoundingClientRect());
    const overlap = (a, b) => a.left < b.right - .1 && b.left < a.right - .1 && a.top < b.bottom - .1 && b.top < a.bottom - .1;
    return captions.length > 0 && captions.every((caption, index) =>
      [...cards, ...captions.slice(0, index)].every(other => !overlap(caption, other)));
  }), 'Selected-path captions must stay readable without covering cards or other captions');
  const empty = await page.$eval(canvas, svg => {
    const bounds = svg.getBoundingClientRect();
    for (let y = bounds.top + 24; y < bounds.bottom - 40; y += 24) {
      for (let x = bounds.left + 24; x < bounds.right - 40; x += 24) {
        if (document.elementFromPoint(x, y) === svg) return { x, y };
      }
    }
    throw new Error('The fixture needs empty canvas for pointer navigation');
  });
  await page.mouse.move(empty.x, empty.y);
  await page.mouse.down(); await page.mouse.move(empty.x + 18, empty.y + 12); await page.mouse.up();
  assert.equal(await headerOpacity(fadedBox), faded);
  const camera = await page.$eval(canvas, svg => svg.getAttribute('viewBox'));
  await page.mouse.click(empty.x + 18, empty.y + 12);
  assert.equal(await page.$eval(canvas, svg => svg.getAttribute('viewBox')), camera);
  assert.equal(await page.$(`${canvas} .edge-label[visibility="visible"]`), null);
  assert.equal(await page.$(`${canvas} .muted`), null);
}

async function checkDomainView(page, screenshot) {
  const tab = mode => `[data-map-focus="design:${mode}"]`;
  const canvas = '#selectedConnectionsCanvas';
  const header = label => `${canvas} [aria-label="Inspect topic: ${label}"]`;
  assert.deepEqual(await page.$$eval('.map-design-choices button', buttons => buttons.map(button => button.textContent)),
    ['Domain', 'High-level design', 'Low-level design', 'Verification', 'Cross-cutting paths']);
  await page.click(tab('domain'));
  assert(new URL(page.url()).searchParams.has('domain'));
  await checkDomainSteps(page, screenshot);
  assert.equal(await page.$('[aria-label="Interface summaries"]'), null);
  assert.equal(await page.$eval('.map-design-kinds legend', node => node.textContent), 'Domain');
  const inventory = await page.evaluate(() => {
    const { view } = window.designReview;
    const controls = [...view.left.querySelectorAll('[data-facet-kind]')];
    const colors = {};
    for (const box of controls) {
      const label = box.closest('label');
      colors[box.dataset.facetKind] = [box.checked, getComputedStyle(box).accentColor,
        getComputedStyle(label).borderLeftColor];
    }
    const cards = [...view.connectionSvg.querySelectorAll('.map-facet')].map(card =>
      [view.scene.nodes[card.dataset.facetId].facet_kind, getComputedStyle(card.querySelector('rect')).stroke]);
    const definition = view.payload.facet_kinds.filter(kind => view.scene.nodes[kind.perspective].area_id === 'area:domain');
    return { colors, cards,
      definedIds: definition.map(kind => kind.id) };
  });
  assert.deepEqual(Object.keys(inventory.colors), inventory.definedIds);
  assert.equal(await page.$('.map-design-legend'), null);
  assert.deepEqual(Object.fromEntries(Object.entries(inventory.colors).map(([kind, [, accent]]) => [kind, accent])), {
    'domain:purpose-and-scope': 'rgb(15, 118, 110)', 'domain:intentions': 'rgb(121, 83, 165)',
    'domain:domain-concepts': 'rgb(53, 104, 173)', 'domain:domain-participants': 'rgb(164, 94, 12)',
    'domain:required-capabilities': 'rgb(70, 122, 59)', 'domain:domain-rules': 'rgb(168, 63, 100)',
  });
  for (const [kind, [checked, accent, swatch]] of Object.entries(inventory.colors)) {
    assert(kind.startsWith('domain:') && checked);
    assert.equal(accent, swatch);
  }
  assert.deepEqual(new Set(inventory.cards.map(([kind]) => kind)), new Set(Object.keys(inventory.colors)));
  for (const [kind, stroke] of inventory.cards) assert.equal(stroke, inventory.colors[kind][1]);
  await page.screenshot({ path: screenshot.replace('.png', '-domain.png'), fullPage: true });
  await checkDesignEmphasis(page, screenshot.replace('.png', '-domain-emphasis.png'), {
    selection: 'Submit a dispatch request', via: 'I want the original destination preserved', distantBox: 'Dispatch request',
    distantArrow: ['I want the original destination preserved', 'domain:concerns-concept', 'Dispatch request'],
    fadedBox: 'The desk MUST keep the stored destination for duplicate IDs within one book',
    fadedArrow: ['The desk MUST keep the stored destination for duplicate IDs within one book', 'domain:applies-to', 'Dispatch request'],
  });
  await page.click(header('Dispatch request'));
  assert.equal(await page.$eval(header('The desk MUST keep the stored destination for duplicate IDs within one book'),
    node => Number(getComputedStyle(node.closest('.facet-controls')).opacity)), 1);
  await page.click('[data-facet-kind="domain:domain-rules"]');
  assert.equal(await page.$(header('The desk MUST keep the stored destination for duplicate IDs within one book')), null);
  await page.click(tab('high-level'));
  assert.equal(await page.$('[aria-label="Perspective colors"]'), null);
  await page.click('[data-facet-kind="domain:required-capabilities"]');
  const domainCards = await page.$$eval(`${canvas} .map-facet`, nodes => nodes.filter(node =>
    window.designReview.view.scene.nodes[node.dataset.facetId].facet_kind.startsWith('domain:'))
    .map(node => getComputedStyle(node.querySelector('rect')).stroke));
  assert(domainCards.length >= 2 && new Set(domainCards).size === 1);
  await page.click(tab('domain'));
  assert.equal(await page.$eval('[data-facet-kind="domain:domain-rules"]', node => node.checked), false);
  assert.equal(await page.$(`${canvas} .map-aspect`), null);
  await page.click('[data-map-focus="Reset this step"]');
  assert.equal(await page.$$eval('.map-design-kinds input[data-facet-kind]:checked', nodes => nodes.length), 1);
  await page.$eval('#selectedConnectionsCanvas', node => node.focus()); await page.keyboard.press('Escape');
  await page.click(tab('explore'));
}

export async function checkDesignViews(page, screenshot) {
  await page.evaluate(async () => {
    const system = await (await window.fixtureFetch('/api/design-explorer/continuous-assurance/system')).json();
    const payload = await (await window.fixtureFetch(`/api/design-explorer/continuous-assurance/system-map?snapshot_id=${encodeURIComponent(system.snapshot_id)}`)).json();
    payload.provenance.modeler = { id: 'compact', revision: 5 };
    payload.snapshot_id = 'guided-browser-fixture';
    history.replaceState(null, '', '/continuous-assurance/system-map/?snapshot_id=guided-browser-fixture');
    const { renderSystemMap } = await import('/assets/continuous-assurance/map/view.mjs');
    const { fetchContinuousAssurance } = await import('/assets/continuous-assurance/routing.mjs');
    const root = document.querySelector('#continuousAssuranceApp');
    const services = { fetchPage: async href => new URL(href, location.origin).pathname.endsWith('/facet')
      ? fetchContinuousAssurance(href) : payload, handleApiError: () => false };
    window.designReview = { root, payload, services, renderSystemMap, view: renderSystemMap(root, payload, services) };
  });
  assert.equal(await page.$eval('.ca-system-map', node => node.dataset.designView), 'domain');
  assert.equal(await page.$eval('.ca-system-map', node => node.dataset.readingStep), 'purpose');
  const button = mode => `.map-design-choices [data-map-focus="design:${mode}"]`;
  const select = id => page.evaluate(id => window.designReview.view.select(id, { inspectOnly: true }), id);
  const setKinds = async selected => {
    const changes = await page.$$eval('.map-design-kinds input[data-facet-kind]', (nodes, selected) => nodes
      .filter(node => node.checked !== selected.includes(node.dataset.facetKind)).map(node => node.dataset.facetKind), selected);
    for (const kind of changes) await page.click(`[data-facet-kind="${kind}"]`);
  };
  const uncluttered = async () => {
    for (const label of ['Participants only', 'All kinds', 'Clear kinds', 'Open low-level design', 'Explore this facet', 'Center in map', 'pin']) {
      assert.equal(await page.$(`[data-map-focus="${label}"]`), null, label);
    }
    assert.equal(await page.$('.map-design-kind-help, .map-design-subject, [data-map-focus="design-layout"], #mapDesignScope'), null);
    assert.equal(await page.$('.map-inspector [aria-label="Search Aspects"]'), null);
    assert.equal(await page.$$eval('.map-inspector a', nodes => nodes.some(node => node.textContent === 'Read article')), false);
  };
  await checkDomainView(page, screenshot);
  await checkDesignSteps(page, screenshot);
  await page.focus(button('high-level')); await page.keyboard.press('Enter');
  assert.equal(await page.$eval('.ca-system-map', n => n.dataset.mapMode), 'focus');
  await page.click('[data-map-focus="reading-step:context"]');
  assert(await page.$eval('[data-map-focus="Reset this step"]', button => button.disabled));
  await setKinds(['domain:purpose-and-scope', 'domain:required-capabilities', 'architecture:system-context', 'architecture:architectural-participants']);
  assert.equal(await page.$('[aria-label="Interface summaries"]'), null);
  await page.click('[data-facet-kind="subsystem-interfaces:interfaces"]');
  const high = await page.evaluate(() => {
    const { view } = window.designReview;
    const facet = id => view.scene.nodes[id].node_kind === 'aspect' ? view.scene.nodes[view.scene.nodes[id].owner] : view.scene.nodes[id];
    const claims = Object.values(view.scene.claims);
    const offering = claims.find(claim => claim.predicate === 'subsystem-design:offers-capability');
    const component = facet(offering.source), capability = facet(offering.target);
    const assignment = claims.find(claim => claim.predicate === 'subsystem-design:belongs-to-participant' && facet(claim.source).id === component.id);
    return { ids: [...view.designSelection.facets], owner: facet(assignment.target).id, component: component.id, capability: capability.label,
      participants: view.payload.nodes.filter(n => n.facet_kind === 'architecture:architectural-participants').map(n => n.id) };
  });
  assert(high.ids.length > 0);
  for (const id of high.participants) assert(high.ids.includes(id));
  // Request submission API → Request handler → Submit a dispatch request.
  await checkDesignEmphasis(page, screenshot.replace('.png', '-high-level-emphasis.png'), {
    selection: 'Submit a dispatch request', via: 'Request handler', distantBox: 'Request submission API',
    distantArrow: ['Request submission API', 'subsystem-interfaces:binds-provider', 'Request handler'],
    fadedBox: 'Dispatch request intake', fadedArrow: ['Parcel desk in a command-line process', 'architecture:serves-pursuit', 'Dispatch request intake'],
  });
  await checkGuidedCameras(page, high.owner);
  assert.equal(await page.$('#selectedConnectionsCanvas .map-perspective-band'), null);
  assert.equal(await page.$('.map-design-legend'), null);
  await select(high.owner); await uncluttered();
  const stable = await page.evaluate(() => {
    const { view } = window.designReview;
    window.designReview.path = document.querySelector('#selectedConnectionsCanvas .edge-path');
    return { ids: [...view.designSelection.facets], box: { ...view.scene.designViewBox } };
  });
  await select(high.ids.find(id => id !== high.owner));
  assert(await page.evaluate(() => window.designReview.path === document.querySelector('#selectedConnectionsCanvas .edge-path')));
  assert.deepEqual(await page.evaluate(() => [...window.designReview.view.designSelection.facets]), stable.ids);
  const inspectedBox = await page.evaluate(() => window.designReview.view.scene.designViewBox);
  // Inspector height can resize the canvas; retain its center and horizontal zoom.
  assert.equal(inspectedBox.width, stable.box.width);
  assert(Math.abs(inspectedBox.x + inspectedBox.width / 2 - stable.box.x - stable.box.width / 2) < 1e-8);
  assert(Math.abs(inspectedBox.y + inspectedBox.height / 2 - stable.box.y - stable.box.height / 2) < 1e-8);
  await setKinds(['architecture:architectural-participants']);
  await page.focus('[data-facet-kind="architecture:architectural-participants"]'); await page.keyboard.press('Space');
  assert.equal(await page.$('#selectedConnectionsCanvas .map-facet'), null);
  assert(await page.$eval('.map-connection-empty', node => !node.hidden && node.textContent.toLowerCase().includes('topic type')));
  await page.keyboard.press('Space');
  assert.deepEqual(await page.evaluate(() => [...window.designReview.view.designSelection.facets].sort()), high.participants.sort());
  await page.click('[data-facet-kind="subsystem-interfaces:interfaces"]');
  await page.$eval('#selectedConnectionsCanvas [data-map-edge]', node => node.focus()); await page.keyboard.press('Enter');
  assert(await page.$('.map-inspector .map-claim'));
  await page.click('[data-facet-kind="subsystem-interfaces:interfaces"]');

  await page.click(button('low-level'));
  await page.click('[data-map-focus="reading-step:components"]');
  const allLowKinds = await page.$$eval('.map-design-kinds input[data-facet-kind]', nodes => nodes.map(node => node.dataset.facetKind));
  await setKinds(allLowKinds);
  const low = await page.evaluate(() => {
    const { view } = window.designReview;
    const areas = ['area:architecture', 'area:subsystem-design', 'area:subsystem-interfaces', 'area:state-management'];
    return { actual: [...view.designSelection.facets].sort(), expected: view.payload.nodes
      .filter(node => node.node_kind === 'facet' && areas.includes(view.scene.nodes[node.owner].area_id)).map(node => node.id).sort() };
  });
  assert.deepEqual(low.actual, low.expected);
  assert(await page.$('[aria-label="Zoom out Low-level design"]'));
  // Book capacity → Request book → Retained requests.
  await checkDesignEmphasis(page, screenshot.replace('.png', '-low-level-emphasis.png'), {
    selection: 'Book capacity', via: 'Request book', distantBox: 'Retained requests',
    distantArrow: ['Request book', 'subsystem-design:maintains-state', 'Retained requests'],
    fadedBox: 'Desk process', fadedArrow: ['Desk process', 'architecture:hosts-participant', 'Request handler'],
  });
  await checkGuidedSubjects(page);
  await setKinds(allLowKinds);
  assert.equal(await page.$$eval('#selectedConnectionsCanvas .map-facet', nodes => nodes.length), low.expected.length);
  assert.equal(await page.$('#selectedConnectionsCanvas .map-perspective-band'), null);
  assert.deepEqual(await page.$$eval('.map-design-kinds input[data-facet-kind]', nodes => [...new Set(nodes.map(node => node.dataset.facetKind.split(':')[0]))]),
    ['architecture', 'subsystem-design', 'subsystem-interfaces', 'state-management']);
  await select(high.component); await uncluttered();
  assert(await page.$$eval('.map-design-inspect h3', nodes => nodes.some(node => node.textContent === 'Offered capabilities')));
  assert(await page.$$eval('.map-design-inspect button', (nodes, label) => nodes.some(node => node.textContent === label), high.capability));
  // Old Aspect search text must not hide the captured article's Aspect content.
  await page.evaluate(id => {
    const { view } = window.designReview; view.scene.childBrowsers[id] = { search: 'no-such-aspect' }; view.renderSelection();
  }, high.component);
  await page.waitForSelector('.map-inspector article h3');
  assert.equal(await page.$('.map-inspector .map-aspect-list'), null);
  await page.click('[data-facet-kind="subsystem-design:components"]');
  assert.equal(await page.evaluate(() => window.designReview.view.scene.selected), null);
  assert.equal(await page.$(`#selectedConnectionsCanvas [data-facet-header="${high.component}"]`), null);
  await page.click(button('high-level'));
  assert.deepEqual(await page.$$eval('.map-design-kinds input[data-facet-kind]:checked', nodes => nodes.map(node => node.dataset.facetKind)), ['architecture:architectural-participants']);
  await page.click(button('low-level'));
  assert.equal(await page.$eval('[data-facet-kind="subsystem-design:components"]', node => node.checked), false);
  await page.click('[data-map-focus="Reset this step"]');
  assert.deepEqual(await page.$$eval('.map-design-kinds input[data-facet-kind]:checked', nodes => nodes.map(node => node.dataset.facetKind)),
    ['architecture:architectural-participants', 'subsystem-design:components']);
  await setKinds(allLowKinds);
  assert.deepEqual(await page.evaluate(() => [...window.designReview.view.designSelection.facets].sort()), low.expected);
  await select(high.owner);
  assert.equal(await page.$('#selectedConnectionsCanvas [data-toggle-facet]'), null);
  await page.click('.map-connections-pane [data-map-focus="Fit"]');
  await page.$eval('#selectedConnectionsCanvas [data-map-edge]', node => node.focus()); await page.keyboard.press('Enter');
  assert(await page.$('.map-claim'));
  await page.$eval('#selectedConnectionsCanvas', n => n.focus()); await page.keyboard.press('ArrowRight');
  const saved = await page.evaluate(() => {
    const { view } = window.designReview; view.persistence.flush();
    return { box: view.scene.designViewBox };
  });
  await page.evaluate(() => {
    const state = window.designReview; state.view = state.renderSystemMap(state.root, state.payload, state.services);
  });
  assert.equal(await page.$eval('.ca-system-map', n => n.dataset.designView), 'low-level');
  const restoredBox = await page.evaluate(() => window.designReview.view.scene.designViewBox);
  for (const key of ['x', 'y', 'width', 'height']) assert(Math.abs(restoredBox[key] - saved.box[key]) < 1e-8);
  await page.screenshot({ path: screenshot.replace('.png', '-guided-low.png'), fullPage: true });
  await page.evaluate(() => {
    const state = window.designReview;
    history.replaceState(null, '', '/continuous-assurance/system-map/?snapshot_id=guided-browser-fixture&design=high-level&scope=retired-subsystem');
    state.view = state.renderSystemMap(state.root, state.payload, state.services);
  });
  assert.equal(new URL(page.url()).searchParams.has('scope'), false);
  assert.equal(await page.evaluate(() => window.designReview.view.scene.selected), null);
  assert.deepEqual(await page.$$eval('.map-design-kinds input[data-facet-kind]:checked', nodes => nodes.map(node => node.dataset.facetKind)), ['architecture:architectural-participants']);
  await page.click(button('explore')); await select(high.owner); await uncluttered();
  assert(await page.$('.map-perspectives'));
  assert.equal(await page.$('.map-design-kinds [data-facet-kind]'), null);
  assert(await page.$('#systemMapCanvas .map-perspective'));
  await page.click(button('high-level')); await page.click('[data-map-focus="Reset this step"]');
  assert.deepEqual(await page.$$eval('.map-design-kinds input[data-facet-kind]:checked', nodes => nodes.map(node => node.dataset.facetKind)),
    ['domain:purpose-and-scope', 'architecture:system-context']);
  await page.screenshot({ path: screenshot.replace('.png', '-guided-high.png'), fullPage: true });
  await page.setViewport({ width: 390, height: 844 });
  for (const mode of ['domain', 'high-level', 'low-level']) {
    await page.click(button(mode));
    await page.waitForFunction(() => document.documentElement.scrollWidth <= window.innerWidth);
    assert(await page.$('.map-design-kinds'));
  }
  await page.screenshot({ path: screenshot.replace('.png', '-guided-mobile.png'), fullPage: true });
  await page.setViewport({ width: 1600, height: 1000 });
  await page.evaluate(() => {
    const state = window.designReview;
    state.view.persistence.flush();
    state.payload.provenance.modeler = { id: 'detailed', revision: 1 };
    state.view = state.renderSystemMap(state.root, state.payload, state.services);
  });
  assert(await page.$eval(button('high-level'), n => n.disabled));
  assert.equal(await page.$eval('.ca-system-map', n => n.dataset.designView), 'explore');
  assert.equal(await page.$eval('.ca-system-map', n => n.dataset.mapMode), 'split');
  assert.equal(new URL(page.url()).searchParams.get('design'), 'explore');
  await checkPartialDesign(page);
  await checkReaderReturn(page);
}
