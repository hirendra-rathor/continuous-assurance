// Chrome interaction tests for guided System Map navigation, camera and inspection restoration,
// and snapshot availability, including Domain-only captures and guided subject links.
// Facet inspection and article return use the real reader and map routes
// with the legacy fixture's Compact identity supplied in the map response.
import assert from 'node:assert/strict';

const tab = mode => `.map-design-choices [data-map-focus="design:${mode}"]`;
const settle = page => page.evaluate(() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve))));
async function camera(page) {
  await settle(page);
  return page.$eval('#selectedConnectionsCanvas', svg => {
    const box = svg.viewBox.baseVal;
    return [box.x + box.width / 2, box.y + box.height / 2, box.width / svg.getBoundingClientRect().width];
  });
}
function sameCamera(a, b) {
  assert(a.every((value, i) => Math.abs(value - b[i]) < 0.001), `Expected camera ${b}, got ${a}`);
}

export async function checkGuidedCameras(page, owner) {
  await page.click(tab('explore'));
  await page.focus('.map-canvas-divider'); await page.keyboard.press('Home');
  await page.click(tab('explore'));
  assert.equal(await page.$eval('.ca-system-map', root => root.dataset.mapMode), 'focus');
  // Open a shared design URL directly from a saved Focus-only exploration.
  await page.evaluate(() => {
    const state = window.designReview;
    state.view.persistence.flush();
    history.replaceState(null, '', '?snapshot_id=guided-browser-fixture&design=high-level');
    state.view = state.renderSystemMap(state.root, state.payload, state.services);
  });
  await page.click(tab('explore'));
  assert.equal(await page.$eval('.ca-system-map', root => root.dataset.mapMode), 'focus');
  await page.focus('.map-canvas-divider'); await page.keyboard.press('Enter');
  await page.evaluate(id => window.designReview.view.show(id), owner);
  await page.click('[aria-label="Zoom in Selected connections"]');
  const explore = await camera(page);
  await page.click(tab('high-level'));
  await page.click('[aria-label="Zoom in High-level design"]');
  const high = await camera(page);
  for (let i = 0; i < 2; i++) {
    await page.click(tab('explore')); sameCamera(await camera(page), explore);
    assert.equal(await page.evaluate(() => window.designReview.view.scene.selected?.id), owner);
    assert.equal(new URL(page.url()).searchParams.get('focus_id'), owner);
    assert.equal(await page.evaluate(() => window.designReview.view.scene.connectionRoot), owner);
    await page.click(tab('high-level')); sameCamera(await camera(page), high);
  }
  // A view-only URL restores that view's own inspection. Reloading while in a
  // guided view also retains the independent Explore selection for the return.
  await page.evaluate(id => {
    const state = window.designReview;
    state.view.select(id, { inspectOnly: true });
    state.view.setDesign('domain');
    state.view.persistence.flush();
    history.replaceState(null, '', '?snapshot_id=guided-browser-fixture&design=high-level');
    state.view = state.renderSystemMap(state.root, state.payload, state.services);
  }, owner);
  assert.equal(await page.evaluate(() => window.designReview.view.scene.selected?.id), owner);
  assert.equal(new URL(page.url()).searchParams.get('focus_id'), owner);
  sameCamera(await camera(page), high);
  await page.click(tab('explore'));
  assert.equal(await page.evaluate(() => window.designReview.view.scene.selected?.id), owner);
  assert.equal(new URL(page.url()).searchParams.get('focus_id'), owner);
  sameCamera(await camera(page), explore);
  await page.click(tab('high-level'));
  await page.evaluate(() => {
    const { view } = window.designReview;
    view.setDesign('domain');
    view.scene.designStates[`high-level:${view.scene.readingSteps['high-level']}`].selected = { type: 'node', id: 'missing-subject' };
    view.setDesign('high-level');
  });
  assert.equal(await page.evaluate(() => window.designReview.view.scene.selected), null);
  assert.equal(new URL(page.url()).searchParams.has('focus_id'), false);
  // Overview disclosure and request status changes have no effect on the guided layout.
  assert(await page.evaluate(async id => {
    const { view } = window.designReview;
    view.setMode('split');
    const layout = view.connectionCanvas.layout;
    view.toggle(view.scene.nodes[id].owner); view.toggle(view.scene.nodes[id].owner);
    await view.run(async () => {});
    view.setMode('focus');
    return layout === view.connectionCanvas.layout;
  }, owner));
  await page.click(tab('explore'));
  await page.$eval('#selectedConnectionsCanvas .map-facet-controls.muted [data-facet-header]', n => n.focus());
  await page.keyboard.press('Enter');
  await page.$eval('#selectedConnectionsCanvas [data-map-edge]', n => n.focus()); await page.keyboard.press('Enter');
  await page.click(tab('high-level')); await page.click(tab('explore'));
  assert.equal(await page.evaluate(() => window.designReview.view.scene.selected), null);
  assert(await page.$('#selectedConnectionsCanvas [data-map-edge]'));
  await page.$eval('#selectedConnectionsCanvas', node => node.focus()); await page.keyboard.press('Escape');
  assert.equal(await page.evaluate(() => window.designReview.view.scene.connectionRoot), null);
  assert.deepEqual(await page.evaluate(() => window.designReview.view.scene.revealedPaths), []);
  await page.click(tab('high-level'));

}

export async function checkGuidedSubjects(page) {
  const subjects = await page.evaluate(() => {
    const { view } = window.designReview, { nodes, claims } = view.scene;
    const assigned = Object.values(claims).find(claim => claim.predicate === 'architecture:allocates-capability');
    const facet = id => nodes[id].node_kind === 'aspect' ? nodes[id].owner : id;
    view.select(facet(assigned.source), { inspectOnly: true });
    const edge = view.connectionCanvas.edges.find(edge => nodes[edge.claims[0].source]?.node_kind === 'aspect');
    return { capability: facet(assigned.target), aspect: edge.claims[0].source, facet: facet(edge.claims[0].source),
      edge: edge.id, overview: view.scene.expanded.slice() };
  });
  await page.click('.map-design-inspect button');
  assert.equal(await page.evaluate(() => window.designReview.view.scene.selected.id), subjects.capability);
  assert.equal(await page.$eval('.ca-system-map', root => root.dataset.designView), 'low-level');
  assert.equal(await page.$(`#selectedConnectionsCanvas [data-facet-header="${subjects.capability}"]`), null);
  const step = await page.$eval('.ca-system-map', root => root.dataset.readingStep);
  await page.click('[data-map-focus="reading-step:state"]');
  await page.click(`[data-map-focus="reading-step:${step}"]`);
  assert.equal(await page.evaluate(() => window.designReview.view.scene.selected?.id), subjects.capability);
  assert.equal(new URL(page.url()).searchParams.get('focus_id'), subjects.capability);
  await page.click(tab('high-level'));
  await page.click(tab('low-level'));
  assert.equal(await page.evaluate(() => window.designReview.view.scene.selected?.id), subjects.capability);
  assert.equal(new URL(page.url()).searchParams.get('focus_id'), subjects.capability);
  assert.equal(await page.$(`#selectedConnectionsCanvas [data-facet-header="${subjects.capability}"]`), null);
  await page.$$eval('#selectedConnectionsCanvas [data-map-edge-id]', (buttons, id) =>
    buttons.find(button => button.dataset.mapEdgeId === id).focus(), subjects.edge);
  await page.keyboard.press('Enter');
  await page.click('.map-claim [data-map-focus="source"]');
  assert(await page.$(`#selectedConnectionsCanvas .selected[data-facet-id="${subjects.facet}"]`));
  assert.equal(new URL(page.url()).searchParams.get('focus_id'), subjects.aspect);
  await page.evaluate(id => {
    const { view } = window.designReview;
    view.show(view.scene.nodes[id].owner);
  }, subjects.facet);
  assert.equal(await page.$eval('.ca-system-map', root => root.dataset.mapMode), 'focus');
  assert.deepEqual(await page.evaluate(() => window.designReview.view.scene.expanded), subjects.overview);

  // Both title lines select the card at their actual pointer coordinates.
  const previousTitle = await page.evaluate(id => {
    const { view } = window.designReview, node = view.scene.nodes[id], title = node.label;
    node.label = 'A guided facet title long enough to wrap its final words onto a second line';
    view.draw({ overview: false }); view.connectionCanvas.focus(id);
    return title;
  }, subjects.facet);
  await settle(page);
  const header = `#selectedConnectionsCanvas [data-facet-header="${subjects.facet}"]`;
  const point = await page.$eval(header, node => {
    node.scrollIntoView({ block: 'nearest' });
    const lines = node.querySelectorAll('tspan');
    if (lines.length !== 2) throw new Error('Expected a two-line title');
    const p = new DOMPoint(20, 61).matrixTransform(node.getScreenCTM());
    return { x: p.x, y: p.y };
  });
  await page.mouse.click(point.x, point.y);
  assert.equal(await page.evaluate(() => window.designReview.view.scene.selected.id), subjects.facet);

  await page.evaluate(({ id, title }) => {
    const { view } = window.designReview;
    view.scene.nodes[id].label = title;
    view.resetDesign();
  }, { id: subjects.facet, title: previousTitle });
}

export async function checkPartialDesign(page) {
  await page.evaluate(() => {
    const state = window.designReview;
    const full = { ...state.payload, snapshot_id: 'partial-guided-fixture',
      provenance: { ...state.payload.provenance, modeler: { id: 'compact', revision: 5 } } };
    const architecture = full.nodes.find(node => node.area_id === 'area:architecture');
    const partial = { ...full, nodes: [architecture], claims: [], discovery: [], facet_kinds: [],
      availability: [{ perspective: architecture.id, available: true }, { perspective: 'example:subsystem-design',
        available: false, blocked_dependencies: ['example:state-management'], diagnostics: [{ message: 'Fixture dependency unavailable' }] }] };
    history.replaceState(null, '', '?snapshot_id=partial-guided-fixture&design=low-level');
    state.view = state.renderSystemMap(state.root, partial, { ...state.services, fetchPage: async () => full });
  });
  for (const mode of ['low-level', 'high-level']) {
    await page.click(tab(mode));
    assert(await page.$eval(tab('domain'), node => node.disabled && node.title.includes('Domain is unavailable')));
    assert.equal(await page.$('.map-design-kinds input[data-facet-kind]'), null);
    assert.match(await page.$eval('.map-connection-empty', node => node.textContent), /No topics have been discovered/);
    assert.match(await page.$eval('.map-unavailable', node => node.textContent), /example:state-management.*Fixture dependency unavailable/);
  }
  await page.click(tab('explore'));
  assert.match(await page.$eval('.map-design-description', node => node.textContent), /Choose a topic/);
  await page.click(tab('high-level'));
  await page.evaluate(async () => {
    const state = window.designReview;
    state.view = state.renderSystemMap(state.root, await state.view.services.fetchPage(), state.services);
  });
  await page.waitForSelector('.map-design-kinds input[data-facet-kind]');
  assert.equal(await page.$eval(tab('domain'), node => node.disabled), false);
  assert.equal(await page.$('.map-unavailable'), null);
  await page.evaluate(() => {
    const state = window.designReview, full = state.view.payload;
    const domain = full.nodes.find(node => node.area_id === 'area:domain');
    const snapshot = { ...full, snapshot_id: 'empty-domain-fixture', nodes: [domain], claims: [],
      facet_kinds: full.facet_kinds.filter(kind => kind.perspective === domain.id),
      discovery: full.discovery.filter(item => item.perspective === domain.id),
      availability: full.availability.filter(item => item.perspective === domain.id) };
    const extra = { ...full.nodes.find(node => node.node_kind === 'facet' && node.owner === domain.id),
      id: 'unlisted-domain-facet', facet_kind: 'domain:unlisted', label: 'Unlisted domain facet' };
    history.replaceState(null, '', '?snapshot_id=empty-domain-fixture&domain');
    state.view = state.renderSystemMap(state.root, snapshot, { ...state.services,
      fetchPage: async () => ({ ...snapshot, nodes: [domain, extra] }) });
  });
  assert.equal(await page.$eval(tab('domain'), node => node.getAttribute('aria-pressed')), 'true');
  assert(await page.$eval(tab('high-level'), node => node.disabled));
  assert.equal(await page.$$eval('.map-design-kinds input[data-facet-kind]:checked', nodes => nodes.length), 1);
  assert(await page.$$eval('.map-design-kinds small', nodes => nodes.every(node => node.textContent === '0')));
  assert.match(await page.$eval('.map-connection-empty', node => node.textContent), /No topics have been discovered/);
  assert.equal(await page.$eval('.map-design-coverage', node => node.textContent), '0 of 0 topics shown.');
  await page.click(tab('explore'));
  assert.match(await page.$eval('.map-design-description', node => node.textContent), /Choose a topic/);
  await page.click(tab('domain'));
  await page.evaluate(async () => {
    const state = window.designReview;
    state.view = state.renderSystemMap(state.root, await state.view.services.fetchPage(), state.services);
  });
  await page.waitForSelector('[data-facet-kind="domain:unlisted"]');
  assert.match(await page.$eval('.map-connection-empty', node => node.textContent), /No topics are shown for this step/);
  await page.click('[data-facet-kind="domain:unlisted"]');
  const colors = await page.evaluate(() => {
    const input = document.querySelector('[data-facet-kind="domain:unlisted"]');
    const card = document.querySelector('#selectedConnectionsCanvas [data-facet-id="unlisted-domain-facet"] rect');
    return [getComputedStyle(card).stroke, getComputedStyle(input).accentColor, getComputedStyle(input.closest('label')).borderLeftColor];
  });
  assert.deepEqual(colors, Array(3).fill('rgb(86, 101, 112)'));
  await page.evaluate(async () => {
    const { view } = window.designReview;
    window.designReview.view = window.designReview.renderSystemMap(view.root,
      { ...view.payload, nodes: [], facet_kinds: [], discovery: [], availability: [] }, view.services);
  });
  assert.equal(await page.$eval(tab('explore'), node => node.getAttribute('aria-pressed')), 'true');
  const unavailable = await page.$eval('.map-design-description', node => node.textContent);
  assert.match(unavailable, /Domain is unavailable/);
  assert.match(unavailable, /Architecture is unavailable/);
  assert.equal(new URL(page.url()).searchParams.has('domain'), false);
  // A target absent from the initial inventory must be looked up before the
  // view decides whether it can reveal that target's kind.
  const late = await page.evaluate(async () => {
    const state = window.designReview;
    const full = { ...state.payload, snapshot_id: 'late-verification-fixture',
      provenance: { ...state.payload.provenance, modeler: { id: 'compact', revision: 8 } } };
    const facet = full.nodes.find(node => node.facet_kind === 'domain:domain-rules');
    const aspect = full.nodes.find(node => node.node_kind === 'aspect' && node.owner === facet.id);
    const partial = { ...full, nodes: full.nodes.filter(node => node.node_kind === 'perspective'), claims: [] };
    history.replaceState(null, '', '?snapshot_id=late-verification-fixture&design=verification');
    state.view = state.renderSystemMap(state.root, partial, { ...state.services,
      fetchPage: async () => ({ ...full, focus_id: aspect.id }) });
    await state.view.show(aspect.id, { fromLink: true });
    return { facet: facet.id, aspect: aspect.id };
  });
  assert.equal(await page.$eval('.ca-system-map', root => root.dataset.designView), 'verification');
  assert(await page.$(`#selectedConnectionsCanvas .selected[data-facet-id="${late.facet}"]`));
  assert.equal(new URL(page.url()).searchParams.get('focus_id'), late.aspect);
}

async function checkFacetReading(page, payload) {
  const inspector = '.map-inspector';
  for (const [mode, title, prose] of [
    ['domain', 'Dispatch request', 'instruction to send a parcel to a destination'],
    ['high-level', 'Request handler', 'retains it through the request book'],
    ['low-level', 'Retained requests', 'keep accepted destinations and recognize duplicate submissions'],
    ['explore', 'Request handler', 'retains it through the request book'],
  ]) {
    await page.click(tab(mode));
    const step = { domain: 'concepts', 'high-level': 'responsibilities', 'low-level': 'state' }[mode];
    if (step) await page.click(`[data-map-focus="reading-step:${step}"]`);
    const canvas = mode === 'explore' ? '#systemMapCanvas' : '#selectedConnectionsCanvas';
    const facet = payload.nodes.find(node => node.node_kind === 'facet' && node.label === title);
    const aspects = payload.nodes.filter(node => node.owner === facet.id).map(node => node.label);
    await page.$eval(`${canvas} [data-facet-header="${facet.id}"]`, node => node.focus());
    await page.keyboard.press('Enter');
    await page.waitForFunction(text => document.querySelector('.map-inspector article')?.textContent.includes(text), {}, prose);
    assert.equal(await page.$eval(`${inspector} > h2`, node => node.textContent), title);
    assert.deepEqual(await page.$$eval(`${inspector} article h3`, items => items.map(item => item.textContent)), aspects);
    assert.equal(await page.$(`${inspector} article table, .map-aspect-list`), null);
    assert.equal(await page.$$eval(`${inspector} > h3`, nodes => nodes.some(node => node.textContent === 'Aspects')), false);
    assert.equal(new URL(page.url()).searchParams.get('focus_id'), facet.id);
    assert.equal(await page.$(`${canvas} [data-toggle-facet="${facet.id}"]`), null);
  }
  await page.$eval('#selectedConnectionsCanvas', node => node.focus()); await page.keyboard.press('Escape');
  await page.click(tab('high-level'));
}

async function checkReturnToMap(page, link, restored) {
  const origin = page.url(), view = await camera(page);
  await Promise.all([page.waitForNavigation(), page.click(link)]);
  await page.waitForSelector('.ca-origin-strip a');
  assert.equal(await page.$eval('.ca-origin-strip a', a => a.href), origin);
  await Promise.all([page.waitForNavigation(), page.click('.ca-origin-strip a')]);
  await page.waitForSelector(restored);
  assert.equal(page.url(), origin);
  sameCamera(await camera(page), view);
}

export async function checkReaderReturn(page) {
  const payload = await page.evaluate(async () => {
    const system = await (await window.fixtureFetch('/api/design-explorer/continuous-assurance/system')).json();
    return (await window.fixtureFetch('/api/design-explorer/continuous-assurance/system-map?snapshot_id=' + encodeURIComponent(system.snapshot_id))).json();
  });
  payload.provenance.modeler = { id: 'compact', revision: 5 };
  const reader = await page.browser().newPage();
  try {
    await reader.setViewport({ width: 1600, height: 1000 });
    await reader.setRequestInterception(true);
    reader.on('request', request => {
      const url = new URL(request.url());
      if (url.pathname.endsWith('/api/design-explorer/continuous-assurance/system-map') && !url.searchParams.has('operation')) {
        return request.respond({ status: 200, contentType: 'application/json', body: JSON.stringify(payload) });
      }
      return request.continue();
    });
    // Shared subject URLs have no saved step to reveal their target. Each
    // navigation starts with empty preferences and must choose a matching step.
    let fresh = await reader.evaluateOnNewDocument(() => sessionStorage.clear());
    try {
      for (const [query, mode, kind, step, aspect] of [
        ['domain', 'domain', 'domain:domain-rules', 'rules', false],
        ['design=high-level', 'high-level', 'architecture:runtime-units', 'runtime', false],
        ['design=low-level', 'low-level', 'subsystem-design:local-capabilities', 'local-capabilities', false],
        ['design=low-level', 'low-level', 'state-management:state-elements', 'state', true],
        ['design=verification', 'verification', 'domain:domain-rules', '', false],
        ['design=verification', 'verification', 'domain:domain-rules', '', true],
      ]) {
        const facet = payload.nodes.find(node => node.node_kind === 'facet' && node.facet_kind === kind);
        const subject = aspect ? payload.nodes.find(node => node.node_kind === 'aspect' && node.owner === facet.id) : facet;
        await reader.goto(new URL(`/continuous-assurance/system-map/?snapshot_id=${payload.snapshot_id}&${query}&focus_id=${encodeURIComponent(subject.id)}`, page.url()).href);
        await reader.waitForSelector(`[data-design-view="${mode}"][data-reading-step="${step}"]`);
        await reader.waitForSelector(`#selectedConnectionsCanvas .selected[data-facet-id="${facet.id}"]`);
        assert.equal(new URL(reader.url()).searchParams.get('focus_id'), subject.id);
        assert.equal(new URL(reader.url()).searchParams.has(mode === 'domain' ? 'domain' : 'design'), true);
        assert.equal(await reader.$('.map-reading-selection'), null);
      }
      // An explicit target link adds its kind to saved Verification choices.
      await reader.click('[data-facet-kind="architecture:architectural-participants"]');
      const verificationUrl = reader.url();
      await reader.click('[data-facet-kind="domain:domain-rules"]');
      await reader.removeScriptToEvaluateOnNewDocument(fresh.identifier);
      fresh = null;
      await reader.goto(verificationUrl);
      await reader.waitForSelector('[data-design-view="verification"] #selectedConnectionsCanvas .selected');
      assert.deepEqual(await reader.$$eval('.map-design-kinds input[data-facet-kind]:checked', nodes => nodes.map(node => node.dataset.facetKind)),
        ['domain:domain-rules', 'architecture:architectural-participants', 'verification:tests']);
      await reader.evaluate(() => sessionStorage.clear());
      // Start the existing article-return scenarios with fresh preferences too.
      await reader.goto(new URL(`/continuous-assurance/system-map/?snapshot_id=${payload.snapshot_id}&design=high-level`, page.url()).href);
    } finally { if (fresh) await reader.removeScriptToEvaluateOnNewDocument(fresh.identifier); }
    await reader.waitForSelector('#selectedConnectionsCanvas [data-facet-header]');
    await checkFacetReading(reader, payload);
    const facet = payload.nodes.find(node => node.node_kind === 'facet' && node.label === 'Request handler');
    const target = payload.nodes.find(node => node.node_kind === 'facet' && node.label === 'Submit a dispatch request');
    await reader.$eval(`#selectedConnectionsCanvas [data-facet-header="${facet.id}"]`, node => node.focus());
    await reader.keyboard.press('Enter');
    const localHeading = `.map-inspector article a[href^="${new URL(facet.href, reader.url()).href}#"]`;
    await reader.waitForSelector(localHeading);
    const facetUrl = reader.url();
    const facetOrigin = () => reader.evaluate(async id => {
      const { readOrigin } = await import('/assets/continuous-assurance/state.mjs');
      return readOrigin(id);
    }, facet.id);
    await reader.click(localHeading);
    assert.equal(reader.url(), facetUrl);
    assert.equal(await facetOrigin(), null, 'Following an in-place heading does not create a return link');
    const headingHref = await reader.$eval(localHeading, link => link.href);
    const newTabModifier = process.platform === 'darwin' ? 'Meta' : 'Control';
    await reader.keyboard.down(newTabModifier);
    try {
      const [target] = await Promise.all([
        reader.browser().waitForTarget(tab => tab.url() === headingHref), reader.click(localHeading),
      ]);
      const articleTab = await target.page();
      await articleTab.waitForSelector('.ca-aspect-content');
      await articleTab.close();
    } finally {
      await reader.keyboard.up(newTabModifier);
    }
    assert.equal(reader.url(), facetUrl);
    assert.equal(await facetOrigin(), null, 'Opening the heading in a new tab leaves the map tab’s origin untouched');
    await checkReturnToMap(reader, `.map-inspector article a[href^="${target.href}#"]`, '.map-inspector article');
    assert.equal(await reader.$eval('.map-inspector > h2', node => node.textContent), facet.label);
    const domainUrl = new URL(`/continuous-assurance/system-map/?snapshot_id=${payload.snapshot_id}&domain`, page.url()).href;
    await reader.goto(domainUrl);
    await reader.waitForSelector('[data-design-view="domain"] [data-facet-kind]');
    await reader.click('[data-map-focus="reading-step:concepts"]');
    await reader.click('[data-facet-kind="domain:domain-rules"]');
    await reader.click('[aria-label="Inspect topic: Dispatch request"]');
    await reader.click('[aria-label="Zoom in Domain"]');
    const domainCamera = await camera(reader);
    const savedDomainUrl = reader.url();
    await reader.reload();
    await reader.waitForSelector('[data-design-view="domain"] #selectedConnectionsCanvas .map-facet.selected');
    assert.equal(reader.url(), savedDomainUrl);
    assert.equal(await reader.$eval('.ca-system-map', node => node.dataset.readingStep), 'concepts');
    assert.equal(await reader.$eval('[data-facet-kind="domain:domain-rules"]', node => node.checked), true);
    sameCamera(await camera(reader), domainCamera);
  } finally { await reader.close(); }
}
