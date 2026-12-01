// Chrome interaction checks for captured System Map navigation, simplified
// inspection, and scene restoration after reload and reader navigation.
import { openExplorer } from "./browser_session.mjs";
import assert from 'node:assert/strict';
import { launch } from 'puppeteer';
import { verifyGraphPaneDividers } from './navigation_browser_checks.mjs';
import { checkMapReview } from './system_map_review_browser.mjs';
import { checkMapRelationships, checkMapReachability, checkSplitView } from './system_map_relationships_browser.mjs';
import { checkDesignViews } from './system_map_design_browser.mjs';
import { checkFocusRendering } from './system_map_focus_browser.mjs';
const [url, launchFile, executablePath, screenshot] = process.argv.slice(2);
const browser = await launch({ executablePath, headless: true, args: ['--disable-background-networking'] });
try {
  const page = await browser.newPage();
  await openExplorer(page, launchFile);
  await page.evaluateOnNewDocument(() => {
    try { localStorage.setItem('design-explorer.appearance', 'light'); } catch {}
  });
  await page.setViewport({ width: 1600, height: 1000 });
  const errors = []; page.on('pageerror', error => { errors.push(String(error)); console.error(error.stack); });
  await page.goto(url);
  await page.waitForSelector('a[href*="system-map"]');
  await page.setRequestInterception(true);
  const rejectDiscovery = request => {
    const target = new URL(request.url());
    if (target.pathname === '/api/design-explorer/continuous-assurance/system-map') {
      return request.respond({ status: 503, contentType: 'application/json', body: JSON.stringify({
        kind: 'continuous-assurance-api-error', error: { code: 'view-unavailable', message: 'Discovery failed.',
          system_api_href: '/api/design-explorer/continuous-assurance/system' },
      }) });
    }
    return request.continue();
  };
  page.on('request', rejectDiscovery);
  await Promise.all([page.waitForNavigation(), page.click('a[href*="system-map"]')]);
  await page.waitForSelector('.ca-error-actions button');
  assert.match(await page.$eval('.ca-transport-failure', node => node.textContent), /Discovery failed/);
  await page.setRequestInterception(false);
  page.off('request', rejectDiscovery);
  await Promise.all([page.waitForNavigation(), page.click('.ca-error-actions button')]);
  await page.waitForSelector('[data-map-focus="design:explore"]');
  await page.click('[data-map-focus="design:explore"]');
  await page.waitForSelector('#systemMapCanvas .map-perspective');
  await verifyGraphPaneDividers(page, {
    left: 'mapControls', right: 'mapInspector', center: '.map-center', minCenter: 420, threeColumnWidth: 1101,
  });
  await page.setViewport({ width: 1101, height: 1000 });
  const inspectorGrip = '[role="separator"][aria-controls="mapInspector"]';
  await page.waitForFunction(selector => Number(document.querySelector(selector).ariaValueMax) < 520, {}, inspectorGrip);
  const limitWithControls = await page.$eval(inspectorGrip, node => Number(node.ariaValueMax));
  await page.click('[data-map-focus="Graph controls"]');
  await page.waitForFunction(selector => Number(document.querySelector(selector).ariaValueMax) === 520, {}, inspectorGrip);
  await page.click('[data-map-focus="Graph controls"]');
  await page.waitForFunction((selector, limit) => Number(document.querySelector(selector).ariaValueMax) === limit, {}, inspectorGrip, limitWithControls);
  await page.setViewport({ width: 1600, height: 1000 });
  // Reader URLs come from the captured graph; the inspector no longer links
  // to subject articles. Browser Back still restores the prior map scene.
  const openArticle = async id => {
    const href = await page.evaluate(async id => {
      const snapshot = new URL(location.href).searchParams.get('snapshot_id');
      const payload = await (await window.fixtureFetch(`/api/design-explorer/continuous-assurance/system-map?snapshot_id=${encodeURIComponent(snapshot)}`)).json();
      return payload.nodes.find(node => node.id === id).href;
    }, id);
    await page.goto(new URL(href, page.url()).href);
  };
  await page.click('[data-map-focus="design:verification"]');
  const selectedKinds = () => page.$$eval('.map-design-kinds input[data-facet-kind]:checked', inputs => inputs.map(input => input.dataset.facetKind));
  assert.deepEqual(await selectedKinds(), ['verification:tests']);
  assert.equal(await page.$('[data-facet-kind="state-management:state-elements"]'), null);
  const testCard = '#selectedConnectionsCanvas [data-facet-header^="example:verification:"]';
  await page.$eval(testCard, node => node.focus()); await page.keyboard.press('Enter');
  assert.match(await page.$eval('.map-inspector', node => node.textContent), /Intended test targets/);
  const targets = '.map-test-targets';
  assert.match(await page.$eval(targets, list => list.innerText), /Domain/);
  assert.equal(await page.$(`${targets} :is(button, a, [tabindex])`), null);
  await page.click(`${targets} li`);
  assert.deepEqual(await selectedKinds(), ['verification:tests']);
  assert(await page.$('#selectedConnectionsCanvas .map-facet.selected[data-facet-id^="example:verification:"]'));
  await page.click('[data-facet-kind="domain:domain-rules"]');
  const targetArrow = '#selectedConnectionsCanvas [data-map-edge][aria-label*=" targets "]';
  await page.waitForSelector(targetArrow);
  assert.equal(await page.$eval('#selectedConnectionsCanvas .edge-label text', node => node.textContent), 'targets');
  await page.$eval(targetArrow, node => node.focus()); await page.keyboard.press('Enter');
  assert.match(await page.$eval('.map-inspector', node => node.textContent), /intended test target/);
  await page.click('[data-map-focus="Reset view"]');
  assert.deepEqual(await selectedKinds(), ['verification:tests']);
  await page.click('[data-map-focus="design:explore"]');
  const initial = await page.$$eval('#systemMapCanvas .map-perspective', nodes => nodes.length);
  assert.equal(initial, 6);
  const perspectives = await page.$$eval('#systemMapCanvas .map-perspective', nodes => nodes.map(node => ({
    id: node.dataset.facetId, x: node.transform.baseVal.getItem(0).matrix.e,
    y: node.transform.baseVal.getItem(0).matrix.f,
  })));
  assert.deepEqual(perspectives.map(node => node.id), ['domain', 'architecture', 'subsystem-design',
    'subsystem-interfaces', 'state-management', 'verification'].map(area => `example:${area}`));
  assert(perspectives.every((node, index) => node.y === 0 && (!index || node.x > perspectives[index - 1].x)));
  assert(await page.$('#systemMapCanvas .map-facet'));
  assert.equal(await page.$('#systemMapCanvas .map-aspect'), null);
  assert(await page.$$eval('.map-facet-kind-controls [data-toggle-facet]', nodes => nodes.every(node => node.getAttribute('aria-expanded') === 'true')));
  assert.equal(await page.$('.map-left [data-map-focus^="predicate:"], .map-left [data-map-focus="All predicates"]'), null);
  assert.deepEqual(await page.$$eval('.map-perspectives legend', nodes => nodes.map(node => node.textContent)), ['Perspectives']);
  assert.ok(await page.$$eval('.map-perspectives label', rows => rows.every(row => {
    const name = row.querySelector('span'), line = getComputedStyle(name, '::after');
    return parseFloat(line.width) > 0 && line.borderTopColor === getComputedStyle(row.querySelector('input')).accentColor
      && name.getBoundingClientRect().right <= row.querySelector('small').getBoundingClientRect().left;
  })));
  await page.screenshot({ path: screenshot, fullPage: true });
  await page.$eval('#systemMapCanvas [data-facet-header="example:domain:domain-rules/example"]', node => node.focus());
  await page.keyboard.press('Enter');
  await page.$eval('#selectedConnectionsCanvas [data-facet-header^="example:verification:"]', node => node.focus());
  await page.keyboard.press('Enter');
  const testTarget = await page.waitForSelector('#selectedConnectionsCanvas [data-map-edge][aria-label*=" targets "]');
  await testTarget.evaluate(node => node.focus());
  await page.keyboard.press('Enter');
  assert.match(await page.$eval('.map-inspector', node => node.textContent), /intended test target.*test source to assess what its assertions check/);
  assert.match(await page.$eval('.map-inspector', node => node.textContent), /does not assert a new claim about the topics or their kinds/);
  const state = 'example:state-management';
  const facetId = await page.$$eval('#systemMapCanvas .map-facet', (nodes, state) => nodes.find(node => node.dataset.facetId.startsWith(state + ':')).dataset.facetId, state);
  await page.$eval(`#systemMapCanvas [data-facet-header="${facetId}"]`, node => node.focus());
  await page.keyboard.press('Enter');
  await page.waitForSelector('.map-inspector article h3');
  assert.equal(await page.$('.map-inspector .map-aspect-list'), null);
  assert.equal(await page.$('.map-inspector .map-claims'), null);
  assert.equal(await page.$('.map-inspector [data-map-focus="Incoming"], .map-inspector [data-map-focus="Outgoing"], .map-inspector [data-map-focus="Both directions"]'), null);
  // A selected Facet can remain inside a closed kind across reload and article
  // return. Restoring that scene must not reveal it or recenter the viewport.
  const kindId = await page.evaluate(async facetId => {
    const params = new URLSearchParams(location.search);
    params.delete('focus_id');
    params.delete('design');
    const payload = await (await window.fixtureFetch('/api/design-explorer/continuous-assurance/system-map?' + params)).json();
    const facet = payload.nodes.find(node => node.id === facetId);
    return JSON.stringify(['facet-kind', facet.owner, facet.facet_kind]);
  }, facetId);
  await page.$$eval('#systemMapCanvas [data-toggle-facet]', (nodes, id) => nodes.find(node => node.dataset.toggleFacet === id).focus(), kindId);
  await page.keyboard.press('Enter');
  const savedView = await page.$eval('#systemMapCanvas', node => node.getAttribute('viewBox'));
  const selectedTitle = await page.$eval('.map-inspector h2', node => node.textContent);
  const assertClosedSelection = async () => {
    await page.waitForFunction(() => document.querySelector('.ca-system-map')?.getAttribute('aria-busy') === 'false');
    assert.equal(await page.$(`#systemMapCanvas [data-facet-header="${facetId}"]`), null);
    assert.equal(await page.$eval('.map-inspector h2', node => node.textContent), selectedTitle);
    assert.equal(await page.$eval('#systemMapCanvas', node => node.getAttribute('viewBox')), savedView);
    assert.equal(new URL(page.url()).searchParams.get('focus_id'), facetId);
  };
  await page.reload();
  await assertClosedSelection();
  await openArticle(facetId);
  await page.waitForSelector('.ca-reading-header');
  await page.goBack();
  await assertClosedSelection();
  await page.$$eval('#systemMapCanvas [data-toggle-facet]', (nodes, id) => nodes.find(node => node.dataset.toggleFacet === id).focus(), kindId);
  await page.keyboard.press('Enter');
  assert.equal(await page.$(`#systemMapCanvas [data-toggle-facet="${facetId}"]`), null);
  assert.equal(await page.$eval('.map-facet-controls .node-kicker', n => n.textContent), 'Sections loaded');
  assert.equal(await page.$('.map-inspector input[aria-label="Search Aspects"]'), null);
  await page.waitForSelector('.map-inspector article h3');
  assert.equal(await page.$('.map-inspector .map-aspect-list'), null);
  await page.$eval('#systemMapCanvas', node => node.focus()); await page.keyboard.press('f');
  const focus = 'example:architecture:architectural-participants/example:role-and-scope';
  // Select a captured endpoint known to have a cross-Perspective claim.
  const snapshot = new URL(page.url()).searchParams.get('snapshot_id');
  const options = new URLSearchParams({ snapshot_id: snapshot, focus_id: focus });
  await page.goto(new URL('/continuous-assurance/system-map/?' + options, url).href);
  await page.waitForSelector('#systemMapCanvas .map-facet.selected');
  await page.waitForFunction(() => document.querySelector('.ca-system-map')?.getAttribute('aria-busy') === 'false');
  // Subject inspection retains its source without article controls or claim lists.
  // Original claims remain available when explicitly inspecting a map arrow.
  assert.equal(await page.$('.map-inspector .map-claims'), null);
  const ownerFacet = await page.$eval('.map-owner-trail button:last-child', node => node.dataset.mapFocus.slice('owner:'.length));
  await page.$eval(`#systemMapCanvas [data-facet-header="${ownerFacet}"]`, node => node.focus());
  await page.keyboard.press('Enter');
  const source = 'example:subsystem-interfaces:interfaces/example:interface-definition';
  const sourceSelector = `#systemMapCanvas .map-aspect[data-map-node="${source}"]`;
  assert.equal(await page.$(sourceSelector), null, 'The incoming claim source starts hidden in the overview');
  await page.$eval('#selectedConnectionsCanvas [data-facet-header="example:subsystem-interfaces:interfaces/example"]', node => node.focus());
  await page.keyboard.press('Enter');
  await page.$eval('#selectedConnectionsCanvas [data-map-edge][aria-label*=" is provided by "]' , node => node.focus());
  await page.keyboard.press('Enter');
  assert(await page.$('.map-inspector .map-claim'));
  assert.doesNotMatch(await page.$eval('.map-inspector', node => node.textContent), /intended test target/);
  await page.click('.map-claim [data-map-focus="source"]');
  assert.equal(new URL(page.url()).searchParams.get('focus_id'), source);
  assert.equal(await page.$(sourceSelector), null);
  assert(await page.$('#systemMapCanvas .map-facet.selected[data-facet-id="example:subsystem-interfaces:interfaces/example"]'));
  assert.equal(await page.$('#systemMapCanvas [data-map-edge]'), null);
  assert.equal(await page.$('.map-inspector .map-claims'), null);
  assert.equal(await page.$('.map-inspector [data-map-read]'), null);
  assert(await page.$('.map-inspector .map-source'));
  const visibleBefore = await page.$$eval('#systemMapCanvas .map-facet', nodes => nodes.map(node => node.dataset.facetId).sort());
  await page.screenshot({ path: screenshot.replace('.png', '-connections.png'), fullPage: true });
  await openArticle(source);
  await page.waitForSelector('.ca-reading-header');
  await page.goBack(); await page.waitForSelector('#systemMapCanvas .map-facet.selected');
  assert.deepEqual(await page.$$eval('#systemMapCanvas .map-facet', nodes => nodes.map(node => node.dataset.facetId).sort()), visibleBefore);
  // Reload rediscovers the snapshot and restores navigation. A failed refresh
  // must not erase the already revealed subjects or claims.
  await page.reload();
  await page.waitForFunction(() => document.querySelector('.ca-system-map')?.getAttribute('aria-busy') === 'false');
  let holdFacetRequest;
  await page.setRequestInterception(true);
  page.on('request', request => {
    if (holdFacetRequest && new URL(request.url()).pathname.endsWith('/facet')) return holdFacetRequest(request);
    return request.continue();
  });
  assert(await page.$('#selectedConnectionsCanvas [data-map-edge]'));
  assert.equal(await page.$('[data-map-focus="Refresh discovery"]'), null);
  await page.$eval('#systemMapCanvas', node => node.focus());
  const before = await page.$eval('#systemMapCanvas', node => node.getAttribute('viewBox'));
  await page.keyboard.press('ArrowRight');
  assert.notEqual(await page.$eval('#systemMapCanvas', node => node.getAttribute('viewBox')), before);
  await page.keyboard.press('f');
  await page.setViewport({ width: 390, height: 844 });
  await page.waitForFunction(() => document.documentElement.scrollWidth <= window.innerWidth);
  await page.screenshot({ path: screenshot.replace('.png', '-mobile.png'), fullPage: true });
  const retiredMap = page.url();
  const nextFacetRequest = new Promise(resolve => { holdFacetRequest = resolve; });
  await page.$eval(`#systemMapCanvas [data-facet-header="${ownerFacet}"]`, node => node.focus());
  await page.keyboard.press('Enter');
  const pendingFacet = await nextFacetRequest;
  holdFacetRequest = null;
  await page.$eval('#systemMapCanvas', node => node.focus()); await page.keyboard.press('Escape');
  assert.equal(await page.$('.map-inspector .ca-facet-content'), null);
  await page.evaluate(async () => {
    const response = await window.fixtureFetch('/api/design-explorer/reload', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: '{}' });
    if (!response.ok) throw new Error('Fixture Reload failed.');
  });
  // Retirement applies to the map even after the requesting Facet was deselected.
  await pendingFacet.continue();
  await page.waitForSelector('.ca-snapshot-status');
  assert.match(await page.$eval('#continuousAssuranceApp', node => node.textContent), /That snapshot is no longer active/);
  await page.goto(retiredMap);
  // The retired snapshot triggers a client redirect after the first page loads.
  // Wait for the overview before querying elements in its new document.
  await page.waitForFunction(() => location.pathname === '/');
  await page.waitForSelector('a[href*="system-map"]');
  assert.equal(new URL(page.url()).pathname, '/');
  await page.setViewport({ width: 1600, height: 1000 });
  await checkMapReview(page, screenshot);
  await checkMapRelationships(page, screenshot);
  await checkMapReachability(page, screenshot);
  await checkSplitView(page, screenshot);
  await checkFocusRendering(page, screenshot);
  await checkDesignViews(page, screenshot);
  assert.deepEqual(errors, []);
} finally { await browser.close(); }
