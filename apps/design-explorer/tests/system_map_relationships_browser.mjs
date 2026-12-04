// System Map relationship rendering regressions use synthetic scene records in
// Chrome to verify geometry, label clearance, bounded tooltip previews, and claim
// paging, facet reachability, cumulative path selection, inspection, and keyboard focus.
// The parent scenario covers the real compiler and HTTP boundary; these cases
// isolate presentation behavior, counting card reads instead of timing work.
import assert from 'node:assert/strict';

export async function checkMapRelationships(page, screenshot) {
  await page.evaluate(async () => {
    const { createScene, ingest, expandToFacets } = await import('/assets/continuous-assurance/map/model.mjs');
    const { view } = window.mapReview;
    Object.assign(view.scene, createScene());
    ingest(view.scene, view.payload); expandToFacets(view.scene); view.select('a/f');
  });
  // A large rollup retains its full count but previews only three claim names.
  await page.evaluate(() => {
    const { view } = window.mapReview;
    window.mapReview.cardReads = 0;
    view.scene.claims = Object.fromEntries(Array.from({ length: 203 }, (_, index) => [`bulk-${index}`, {
      id: `bulk-${index}`, source: 'a/f/x', target: 'b/f/x', predicate: 'satisfies',
      get context() { window.mapReview.cardReads++; return `Claim ${index + 1}`; },
    }]));
    view.scene.expanded = ['a', 'b']; view.scene.selected = null;
    view.draw(); view.connectionCanvas.fit();
  });
  const tip = await page.$eval('#selectedConnectionsCanvas [data-map-edge="summary"] title', node => node.textContent);
  assert.equal(tip.split('\n').length, 5);
  assert.match(tip, /^satisfies · Derived from 203 section relationships\n/);
  assert.equal(tip.split('\n').filter(line => line.startsWith('a · Repeated Facet')).length, 3);
  assert.match(tip, /…and 200 more\. Select the connection to inspect all claims\.$/);
  assert.equal(await page.evaluate(() => window.mapReview.cardReads), 0);
  await page.$eval('#selectedConnectionsCanvas [data-map-edge="summary"]', node => node.focus());
  await page.keyboard.press('Enter');
  assert.equal(await page.evaluate(() => window.mapReview.cardReads), 25);
  assert.equal(await page.$eval('.map-claim-range', node => node.textContent), 'Claims 1–25 of 203');
  assert(await page.$eval('[data-map-focus="claims-previous"]', node => node.disabled));
  await page.screenshot({ path: screenshot.replace('.png', '-review-claim-pages.png'), fullPage: true });

  const claimIds = () => page.$$eval('.map-claim', nodes => nodes.map(node => node.dataset.focusScope));
  const seen = await claimIds();
  while (!await page.$eval('[data-map-focus="claims-next"]', node => node.disabled)) {
    await page.evaluate(() => { window.mapReview.cardReads = 0; });
    await page.$eval('[data-map-focus="claims-next"]', node => node.focus());
    await page.keyboard.press('Enter');
    const ids = await claimIds(); seen.push(...ids);
    assert(ids.length <= 25);
    assert.equal(await page.evaluate(() => window.mapReview.cardReads), ids.length);
    // A map redraw keeps the current page and does not build off-page cards.
    await page.evaluate(() => { window.mapReview.cardReads = 0; window.mapReview.view.draw(); });
    assert.deepEqual(await claimIds(), ids);
    assert.equal(await page.evaluate(() => window.mapReview.cardReads), ids.length);
  }
  assert.deepEqual(seen, Array.from({ length: 203 }, (_, i) => `bulk-${i}`));
  assert.equal(await page.$eval('.map-claim-range', node => node.textContent), 'Claims 201–203 of 203');
  assert.equal(await page.evaluate(() => document.activeElement.dataset.mapFocus), 'claims-previous');
  await page.keyboard.press('Enter');
  assert.equal((await claimIds())[0], 'bulk-175');

  // Selecting an endpoint shows only subject details. Returning to the arrow
  // starts its claim pages from the beginning.
  await page.click('.map-claim [data-map-focus="source"]');
  assert.equal(await page.evaluate(() => window.mapReview.view.scene.selected.id), 'a/f/x');
  assert.deepEqual(await claimIds(), []);
  assert.equal(await page.$('.map-claim-pages'), null);
  await page.$eval('#selectedConnectionsCanvas [data-map-edge="summary"]', node => node.focus());
  await page.keyboard.press('Enter');
  assert.equal((await claimIds())[0], 'bulk-0');
  await page.click('[data-map-focus="claims-next"]');
  assert.equal((await claimIds())[0], 'bulk-25');
  // A refreshed collection shorter than the page offset clamps back
  // to an available page rather than leaving an empty inspector.
  await page.evaluate(() => {
    const { view } = window.mapReview;
    view.scene.claims = Object.fromEntries(Object.entries(view.scene.claims).slice(0, 3)); view.draw();
  });
  assert.deepEqual(await claimIds(), ['bulk-0', 'bulk-1', 'bulk-2']);
  assert.equal(await page.$('.map-claim-pages'), null);
}


// Facet focus follows original claims without reversing columns or retaining an old root.
export async function checkMapReachability(page, screenshot) {
  await page.evaluate(async () => {
    const { createScene, ingest, expandToFacets } = await import('/assets/continuous-assurance/map/model.mjs');
    const { view } = window.mapReview;
    Object.assign(view.scene, createScene());
    const areas = ['domain', 'architecture', 'subsystem-design', 'subsystem-interfaces', 'state-management', 'verification'];
    view.order.splice(0, view.order.length, ...areas.map(area => `area:${area}`));
    const names = ['Domain', 'Architecture', 'Subsystem Design', 'Subsystem Interfaces', 'State Management', 'Verification'];
    const ids = ['d', 'a', 'c', 'i', 's', 'v'];
    const subjects = [
      ['d/intent', 'Intentions', 'Explain the system'], ['d/rule', 'Domain rules', 'Retain evidence'],
      ['d/other', 'Intentions', 'Other intent'],
      ['a/worker', 'Architectural participants', 'Worker'], ['a/peer', 'Architectural participants', 'Peer worker'],
      ['a/other', 'Architectural participants', 'Other worker'],
      ['c/reader', 'Components', 'Reader'], ['c/unrelated', 'Components', 'Unrelated component'],
      ['i/api', 'Interfaces', 'Read API'], ['s/record', 'State elements', 'Captured record'],
      ['v/check', 'Checking capabilities', 'Reader check'], ['v/unrelated', 'Checking capabilities', 'Unrelated check'],
    ];
    const nodes = ids.map((id, index) => ({ id, label: names[index], node_kind: 'perspective',
      area_id: `area:${areas[index]}`, version: '0.1.0', dependencies: index ? [] : [{ target: 'v' }] }));
    const kinds = new Map();
    for (const [id, kind, label] of subjects) {
      const perspective = id.split('/')[0];
      kinds.set(kind, { id: kind, perspective, label: kind, aspects: [{ id: 'aspect', label: 'Details', required: true }] });
      nodes.push({ id, owner: perspective, node_kind: 'facet', facet_kind: kind, label },
        { id: id + '/aspect', owner: id, node_kind: 'aspect', aspect_kind: 'aspect', label: 'Details' });
    }
    const claims = [
      ['domain', 'd/intent', 'a/worker'], ['local-domain', 'd/rule', 'd/intent'],
      ['other-domain', 'd/other', 'a/worker'],
      ['peer', 'a/worker', 'a/peer'], ['local-peer', 'a/peer', 'a/other'],
      ['component', 'a/worker', 'c/reader'], ['interface', 'c/reader', 'i/api'],
      ['state', 'i/api', 's/record'], ['check', 'v/check', 's/record'],
      ['cycle', 'v/check', 'd/intent'], ['separate', 'c/unrelated', 'v/unrelated'],
    ].map(([id, source, target]) => ({ id, source: source + '/aspect', target: target + '/aspect', predicate: 'supports' }));
    nodes.push({ id: 'a/worker/extra', owner: 'a/worker', node_kind: 'aspect', aspect_kind: 'extra', label: 'Additional detail' });
    claims.push({ id: 'internal', source: 'a/worker/aspect', target: 'a/worker/extra', predicate: 'supports' });
    view.payload = { ...view.payload, nodes, claims, area_order: [...view.order], facet_kinds: [...kinds.values()],
      availability: ids.map(perspective => ({ perspective, available: true })),
      discovery: ids.map(perspective => ({ perspective, inventory_complete: true, definitions_complete: true,
        relationships_complete: true, limit_reasons: [], unavailable_perspectives: [], diagnostics: [] })) };
    ingest(view.scene, view.payload); expandToFacets(view.scene);
    view.select('a/worker'); view.draw(); view.canvas.fit();
  });
  const connected = () => page.evaluate(() => window.mapReview.view.connectionCanvas.edges
    .flatMap(edge => edge.claims.map(claim => claim.id)).sort());
  const assertOverview = async () => {
    assert.equal(await page.$('#systemMapCanvas [data-map-edge], #systemMapCanvas marker, #systemMapCanvas .muted'), null);
    assert(await page.$$eval('#systemMapCanvas .map-facet, #systemMapCanvas .facet-controls', nodes =>
      nodes.every(node => Number(getComputedStyle(node).opacity) === 1)));
  };
  const bright = () => page.$$eval('#selectedConnectionsCanvas .map-facet:not(.muted)', nodes => nodes.map(n => n.dataset.facetId).sort());
  const toggle = async id => {
    await page.$eval(`#selectedConnectionsCanvas [data-facet-header="${id}"]`, node => node.focus());
    await page.keyboard.press('Enter');
  };
  const positions = () => page.$$eval('#selectedConnectionsCanvas .map-facet', nodes => nodes.map(n => n.getAttribute('transform')));
  assert.deepEqual(await connected(), ['component', 'domain', 'other-domain', 'peer']);
  assert.deepEqual(await bright(), ['a/peer', 'a/worker', 'c/reader', 'd/intent', 'd/other']);
  assert.equal(await page.$('#selectedConnectionsCanvas [data-toggle-facet]'), null);
  assert.match(await page.$eval('.map-inspector details:has(.map-claims)', node => node.textContent), /Relationships within this topic.*supports.*Additional detail/is);
  const initialPositions = await positions();
  await toggle('a/worker');
  assert.deepEqual(await bright(), ['a/peer', 'a/worker', 'c/reader', 'd/intent', 'd/other']);
  assert.deepEqual(await connected(), ['component', 'domain', 'other-domain', 'peer']);
  assert.deepEqual(await page.$$eval('#selectedConnectionsCanvas .edge-label[visibility="visible"] text',
    labels => labels.map(label => label.textContent)), Array(4).fill('supports'));
  assert.equal(await page.evaluate(() => window.mapReview.view.scene.connectionRoot), 'a/worker');
  assert.deepEqual(await positions(), initialPositions);
  for (const id of ['a/peer', 'c/reader', 'd/intent', 'd/other']) await toggle(id);
  await page.$eval('#systemMapCanvas [data-facet-header="a/worker"]', node => node.focus());
  await page.keyboard.press('Enter');
  assert.deepEqual(await connected(), [], 'Inspecting the same root preserves the paths the reader hid');
  await toggle('i/api');
  assert.deepEqual(await connected(), ['component', 'interface']);
  assert.equal(await page.$$eval('#selectedConnectionsCanvas .edge-label[visibility="visible"]', labels => labels.length), 2);
  assert.deepEqual(await bright(), ['a/worker', 'c/reader', 'i/api']);
  await toggle('i/api');
  assert.deepEqual(await connected(), ['component']);
  assert.deepEqual(await bright(), ['a/worker', 'c/reader']);
  await toggle('v/check');
  assert.deepEqual(await connected(), ['check', 'component', 'interface', 'state']);
  await toggle('c/reader');
  assert.deepEqual(await connected(), ['check', 'state']);
  assert.deepEqual(await positions(), initialPositions);
  await assertOverview();
  await page.screenshot({ path: screenshot.replace('.png', '-facet-reachability.png'), fullPage: true });
  const camera = await page.$eval('#systemMapCanvas', svg => svg.getAttribute('viewBox'));
  await page.click('#systemMapCanvas [data-facet-header="d/intent"]');
  assert.deepEqual(await bright(), ['a/worker', 'd/intent', 'd/rule', 'v/check']);
  assert.deepEqual(await connected(), ['cycle', 'domain', 'local-domain']);
  await toggle('d/rule'); await toggle('a/worker');
  assert.deepEqual(await connected(), ['cycle'], 'The direct link takes precedence over the longer path');
  assert.equal(await page.$eval('#systemMapCanvas', svg => svg.getAttribute('viewBox')), camera);
  await assertOverview();
}

// Synchronized panes share the original facet paths while camera, disclosure,
// edge inspection, and restored layout remain independent presentation state.
export async function checkSplitView(page, screenshot) {
  await page.evaluate(async () => {
    const { expandToFacets } = await import('/assets/continuous-assurance/map/model.mjs');
    const { view } = window.mapReview;
    expandToFacets(view.scene); view.scene.hiddenPerspectives = [];
    view.select('a/worker'); view.draw(); view.canvas.fit(); view.connectionCanvas.fit();
  });
  const overview = '#systemMapCanvas', focused = '#selectedConnectionsCanvas';
  const viewport = selector => page.$eval(selector, node => node.getAttribute('viewBox'));
  const focusIds = () => page.$$eval('#selectedConnectionsCanvas .map-facet', nodes => nodes.map(node => node.dataset.facetId).sort());
  const splitter = '.map-canvas-divider';
  assert.deepEqual(await page.$eval(splitter, node => [node.ariaValueMin, node.ariaValueMax, node.ariaValueNow]), ['0', '100', '40']);
  const bounds = await (await page.$(splitter)).boundingBox();
  await page.mouse.move(bounds.x + bounds.width / 2, bounds.y + 20);
  await page.mouse.down(); await page.mouse.move(bounds.x + 60, bounds.y + 20, { steps: 5 }); await page.mouse.up();
  assert(Number(await page.$eval(splitter, n => n.ariaValueNow)) > 40);
  await page.focus(splitter);
  for (const [key, pane] of [['Home', '.map-overview-pane'], ['End', '.map-connections-pane']]) {
    await page.keyboard.press(key);
    assert.equal(await page.$eval(pane, node => node.offsetWidth), 0);
    assert(await page.$eval(splitter, node => node.offsetWidth > 0));
  }
  // Choose a new root while the connections canvas has zero width, then reopen
  // it in increments. The camera should fit both the sliver and the normal pane.
  await page.$eval('#systemMapCanvas [data-facet-header="d/intent"]', n => n.focus()); await page.keyboard.press('Enter');
  await page.focus(splitter);
  for (const key of ['ArrowLeft', 'ArrowLeft', 'Enter']) {
    await page.keyboard.press(key);
    await page.waitForFunction(async () => {
      const { fitBounds } = await import('/assets/continuous-assurance/map/layout.mjs');
      const canvas = window.mapReview.view.connectionCanvas, rect = canvas.svg.getBoundingClientRect();
      const fit = fitBounds(canvas.layout.bounds, rect.width, rect.height);
      return ['x', 'y', 'width', 'height'].every(k => Math.abs(canvas.viewBox[k] - fit[k]) < .01);
    });
  }
  await page.$eval('#systemMapCanvas [data-facet-header="a/worker"]', n => n.focus()); await page.keyboard.press('Enter');
  await page.evaluate(() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve))));
  assert.deepEqual(await focusIds(), ['a/peer', 'a/worker', 'c/reader', 'd/intent', 'd/other', 'i/api', 's/record', 'v/check']);
  for (const [active, other] of [[overview, focused], [focused, overview]]) {
    const before = await viewport(active), unchanged = await viewport(other);
    const bounds = await page.$eval(active, node => { const box = node.getBoundingClientRect(); return { x: box.x, y: box.y }; });
    await page.mouse.move(bounds.x + 8, bounds.y + 8);
    await page.mouse.down(); await page.mouse.move(bounds.x + 40, bounds.y + 32); await page.mouse.up();
    assert.notEqual(await viewport(active), before, 'Dragging the background pans its own viewport');
    assert.equal(await viewport(other), unchanged);
    const panned = await viewport(active);
    await page.mouse.wheel({ deltaY: -140 });
    await page.waitForFunction((selector, previous) => document.querySelector(selector).getAttribute('viewBox') !== previous, {}, active, panned);
    assert.equal(await viewport(other), unchanged, 'Wheel zoom must not move the other viewport');
  }
  await page.click('.map-overview-pane [data-map-focus="Fit"]');
  const fittedOverview = await viewport(overview);
  await page.click('.map-connections-pane [data-map-focus="Fit"]');
  assert.equal(await viewport(overview), fittedOverview, 'Fit affects only its own viewport');
  const initialFocus = await viewport(focused);
  await page.$eval(overview, node => node.focus());
  await page.keyboard.press('ArrowRight');
  assert.equal(await viewport(focused), initialFocus);
  const overviewBox = await viewport(overview);
  await page.$eval(focused, node => node.focus());
  await page.keyboard.press('ArrowDown'); await page.keyboard.press('+');
  assert.notEqual(await viewport(focused), initialFocus);
  assert.equal(await viewport(overview), overviewBox);

  const inspectedViewport = await viewport(focused);
  for (const id of ['d/intent', 'd/other']) {
    await page.$eval(`#selectedConnectionsCanvas [data-facet-header="${id}"]`, n => n.focus());
    await page.keyboard.press('Enter');
    assert.equal(await page.evaluate(() => window.mapReview.view.scene.connectionRoot), 'a/worker');
    assert.equal(await viewport(focused), inspectedViewport);
    assert.equal(await viewport(overview), overviewBox);
  }
  assert.deepEqual(await page.$$eval('#selectedConnectionsCanvas .map-facet:not(.muted)', nodes => nodes.map(n => n.dataset.facetId).sort()),
    ['a/peer', 'a/worker', 'c/reader']);
  assert.deepEqual(await page.$$eval('.map-perspective-band', nodes => nodes.map(node => node.dataset.perspectiveId)), ['d', 'a', 'c', 'i', 's', 'v']);

  // Hiding a Perspective in the overview preserves its reachable facets on the right.
  await page.evaluate(() => { const { view } = window.mapReview; view.select('a/worker'); view.scene.hiddenPerspectives = ['i']; view.draw(); });
  assert.equal(await page.$('#systemMapCanvas [data-facet-header="i/api"]'), null);
  assert(await page.$('#selectedConnectionsCanvas [data-facet-header="i/api"]'));
  const titleFits = await page.evaluate(() => {
    const { view } = window.mapReview;
    const node = view.scene.nodes['a/worker'], original = node.label;
    node.label = 'WWW Workspace Management and Verification '.repeat(3);
    view.draw();
    const header = view.connectionSvg.querySelector('[data-facet-header="a/worker"]');
    const label = header.querySelector('.node-title');
    const fits = label.getComputedTextLength() <= 340 - 28
      && label.textContent.endsWith('…') && header.getAttribute('aria-label').includes(node.label);
    node.label = original; view.draw();
    return fits;
  });
  assert(titleFits, 'A long title fits the facet and keeps its full accessible name');
  const rootIds = await focusIds();
  await page.$eval('#selectedConnectionsCanvas [data-map-edge]', node => node.focus());
  await page.keyboard.press('Enter');
  assert.equal(await page.evaluate(() => window.mapReview.view.scene.selected.viewport), 'connections');
  assert.deepEqual(await focusIds(), rootIds);
  assert(await page.$('.map-inspector .map-claim'));

  const cameras = await page.evaluate(() => ({ overview: { ...window.mapReview.view.scene.viewBox },
    focused: { ...window.mapReview.view.scene.connectionViewBox }, width: document.querySelector('#selectedConnectionsCanvas').getBoundingClientRect().width }));
  await page.focus('.map-canvas-divider'); await page.keyboard.press('Home');
  await page.waitForFunction(() => document.querySelector('.map-overview-pane').offsetWidth === 0);
  assert(await page.evaluate(() => Math.abs(document.querySelector('.map-connections-pane').getBoundingClientRect().width - document.querySelector('.map-viewports').getBoundingClientRect().width) <= 10));
  await page.waitForFunction(cameras => {
    const box = window.mapReview.view.scene.connectionViewBox;
    const width = document.querySelector('#selectedConnectionsCanvas').getBoundingClientRect().width;
    return Math.abs(box.width / width - cameras.focused.width / cameras.width) < .001
      && Math.abs(box.x + box.width / 2 - cameras.focused.x - cameras.focused.width / 2) < .001
      && Math.abs(box.y + box.height / 2 - cameras.focused.y - cameras.focused.height / 2) < .001;
  }, {}, cameras);
  assert.deepEqual(await focusIds(), rootIds);
  await page.focus('.map-canvas-divider'); await page.keyboard.press('Enter');
  await page.waitForFunction(() => document.querySelector('#systemMapCanvas').getBoundingClientRect().width > 0);
  await page.waitForFunction(cameras => {
    const { scene } = window.mapReview.view;
    return ['x', 'y', 'width', 'height'].every(key => Math.abs(scene.viewBox[key] - cameras.overview[key]) < .001
      && Math.abs(scene.connectionViewBox[key] - cameras.focused[key]) < .001);
  }, {}, cameras);
  await page.focus(splitter); await page.keyboard.press('ArrowLeft'); await page.keyboard.press('ArrowLeft');
  await page.waitForFunction(() => {
    const width = document.querySelector('.map-viewports').getBoundingClientRect().width;
    return Math.abs(document.querySelector('.map-overview-pane').getBoundingClientRect().width / width - .3) < .01;
  });
  await page.evaluate(() => {
    const { view } = window.mapReview;
    view.scene.hiddenPerspectives = [];
    view.select('a/worker'); view.canvas.focus('a/worker'); view.connectionCanvas.fit();
  });
  await page.screenshot({ path: screenshot.replace('.png', '-split-view.png'), fullPage: true });
  await page.focus('.map-canvas-divider'); await page.keyboard.press('Home');
  await page.click('[data-map-focus="Graph controls"]');
  await page.click('[data-map-focus="Inspector"]');
  await page.waitForFunction(() => getComputedStyle(document.querySelector('.map-left')).display === 'none'
    && getComputedStyle(document.querySelector('.map-inspector')).display === 'none');
  assert(await page.evaluate(() => Math.abs(document.querySelector('.map-connections-pane').getBoundingClientRect().width
    - document.querySelector('.ca-system-map').getBoundingClientRect().width) <= 10));
  await page.click('.map-connections-pane [data-map-focus="Fit"]');
  await page.screenshot({ path: screenshot.replace('.png', '-focus-only.png'), fullPage: true });
  await page.click('[data-map-focus="Graph controls"]');
  await page.click('[data-map-focus="Inspector"]');
  await page.focus('.map-canvas-divider'); await page.keyboard.press('Enter');

  await page.focus('.map-canvas-divider'); await page.keyboard.press('Home');
  await page.click('[data-map-focus="Inspector"]');
  await page.$eval('#selectedConnectionsCanvas [data-facet-header="a/peer"]', node => node.focus());
  await page.keyboard.press('Enter');
  assert.equal(await page.evaluate(() => window.mapReview.view.scene.connectionRoot), 'a/worker');
  const saved = await page.evaluate(async () => {
    const { view } = window.mapReview;
    const { returnScene } = await import('/assets/continuous-assurance/map/persistence.mjs');
    await new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)));
    view.persistence.flush();
    const saved = returnScene(view.scene);
    // An exploration saved before connection filters were removed must return
    // with all qualifying paths, even if its old predicate no longer exists.
    sessionStorage.setItem(view.persistence.key, JSON.stringify({ ...saved, predicates: ['unknown'] }));
    return saved;
  });
  await page.evaluate(async () => {
    const { view } = window.mapReview;
    const { renderSystemMap } = await import('/assets/continuous-assurance/map/view.mjs');
    window.mapReview.view = renderSystemMap(view.root, view.payload, view.services);
  });
  const restored = await page.evaluate(async () => {
    const { returnScene } = await import('/assets/continuous-assurance/map/persistence.mjs');
    return returnScene(window.mapReview.view.scene);
  });
  for (const key of ['selected', 'connectionRoot', 'revealedPaths', 'splitRatio', 'mapMode', 'controlsOpen', 'inspectorOpen']) {
    assert.deepEqual(restored[key], saved[key], `Restoring the map must preserve ${key}`);
  }
  assert.equal(await page.evaluate(() => 'predicates' in window.mapReview.view.scene), false);
  assert.deepEqual(await focusIds(), rootIds);
  assert(await page.$('#selectedConnectionsCanvas [data-map-edge]'));
  assert.equal(await page.$eval(splitter, node => Number(node.ariaValueNow)), saved.splitRatio);
  for (const viewport of ['viewBox', 'connectionViewBox']) {
    for (const key of ['x', 'y', 'width', 'height']) {
      assert(Math.abs(restored[viewport][key] - saved[viewport][key]) < .001,
        `${viewport}.${key}: restored ${restored[viewport][key]} instead of ${saved[viewport][key]}`);
    }
  }

  assert.equal(await page.$eval(splitter, node => node.ariaValueNow), '0');
  assert.equal(await page.$('#selectedConnectionsCanvas .map-aspect'), null);
  for (const selector of ['[data-facet-header="a/worker"]', '[data-map-edge]']) {
    await page.$eval('#selectedConnectionsCanvas ' + selector, node => node.focus());
    await page.keyboard.press('Enter');
    assert.equal(await page.$eval('.map-inspector', node => getComputedStyle(node).display), 'none');
    assert.equal(await page.$eval('[data-map-focus="Inspector"]', node => node.getAttribute('aria-label')), 'Expand inspector');
    await page.click('[data-map-focus="Inspector"]');
    assert.notEqual(await page.$eval('.map-inspector', node => getComputedStyle(node).display), 'none');
    assert(await page.$('.map-inspector h2'));
    await page.click('[data-map-focus="Inspector"]');
  }
  // Explicit subject navigation must reveal a subject outside the focus graph.
  await page.evaluate(() => window.mapReview.view.show('c/unrelated/aspect'));
  assert.equal(await page.$eval(splitter, node => node.ariaValueNow), '40');
  assert(await page.$('#systemMapCanvas .map-facet.selected[data-facet-id="c/unrelated"]'));
  await page.focus('.map-canvas-divider'); await page.keyboard.press('Home');
  await page.$eval(focused, node => node.focus()); await page.keyboard.press('Escape');
  assert.equal(await page.evaluate(() => document.activeElement.id), 'selectedConnectionsCanvas');
  assert.deepEqual(await focusIds(), []);
  assert.equal(await page.$eval('.map-connection-empty', node => node.hidden), false);
  await page.setViewport({ width: 390, height: 844 });
  await page.waitForFunction(() => document.documentElement.scrollWidth <= window.innerWidth);
  await page.waitForFunction(selector => document.querySelector(selector).getAttribute('aria-orientation') === 'horizontal', {}, splitter);
  await page.focus(splitter); await page.keyboard.press('End');
  assert.equal(await page.$eval('.map-connections-pane', node => node.offsetHeight), 0);
  await page.keyboard.press('ArrowUp');
  assert.equal(await page.$eval(splitter, node => node.ariaValueNow), '95');
  await page.keyboard.press('Enter');
  assert(await page.$eval('.map-connections-pane', node => node.offsetHeight > 0));
  await page.screenshot({ path: screenshot.replace('.png', '-split-mobile.png'), fullPage: true });
  await page.setViewport({ width: 1600, height: 1000 });
}
