// Qualify card navigation, stable Perspective navigation, inline articles,
// accessible load state/headings, evidence filenames and path disclosures,
// fragments, disclosure tabs, and isolated Mermaid
// rendering through real HTTP, including restored topic types and expansions.
// Python supplies a disposable captured corpus; Chrome exercises the rendered UI.
// Browser-only payload variants cover incomplete definition context, prose links,
// and cross-Aspect source labels.
import { openExplorer } from "./browser_session.mjs";
import assert from "node:assert/strict";
import { launch } from "puppeteer";

const [url, launchFile, executablePath, reloadResult] = process.argv.slice(2);
const reloadTimeout = Number(process.env.DESIGN_EXPLORER_RELOAD_TIMEOUT_MS);
assert(Number.isFinite(reloadTimeout) && reloadTimeout > 0);
const browser = await launch({ executablePath, headless: true,
  args: ["--disable-background-networking"] });
try {
  const page = await browser.newPage();
  await openExplorer(page, launchFile);
  await page.evaluateOnNewDocument(() => {
    try { localStorage.setItem('design-explorer.appearance', 'light'); } catch {}
  });
  const errors = [];
  page.on("pageerror", error => errors.push(error.message));
  const enter = async (selector, options) => {
    await Promise.all([page.waitForNavigation(options), page.click(selector)]);
  };
  const view = async name => {
    await page.waitForSelector(`#continuousAssuranceApp[data-view="${name}"][aria-busy="false"]`);
    assert.equal(await page.evaluate(() => {
      const walker = document.createTreeWalker(document.querySelector("#continuousAssuranceApp"), NodeFilter.SHOW_TEXT);
      while (walker.nextNode()) if (walker.currentNode.textContent === "null") return true;
      return false;
    }), false);
  };
  const checkSources = async (target, scope, labels = ['admission.py · lines 1–2', 'settings.py']) => {
    const selector = `${scope} .ca-evidence-source-toggle`;
    await target.waitForSelector(selector);
    assert.deepEqual(await target.$$eval(selector, nodes => nodes.map(node => node.textContent)),
      labels);
    assert.ok(await target.$$eval(`${scope} .ca-evidence-source-path`, nodes => nodes.every(node => node.hidden)));
    assert.equal(await target.$eval(`${scope} .ca-evidence-source`, node => getComputedStyle(node).color), 'rgb(88, 106, 124)',
      'Evidence metadata uses the shared muted text color');
    assert.equal(await target.$eval(`${selector} code`, node => getComputedStyle(node).color), 'rgb(9, 93, 87)');
    const name = await target.$eval(selector, node => node.getAttribute('aria-label'));
    assert.equal(name, 'Source path for admission.py, lines 1–2');
    const before = target.url();
    await target.focus(selector);
    await target.keyboard.press('Enter');
    assert.equal(await target.$eval(selector, node => node.getAttribute('aria-expanded')), 'true');
    assert.equal(await target.$eval(selector, node => node.getAttribute('aria-label')), name);
    assert.match(await target.$eval(`${scope} .ca-evidence-source-path`, node => node.innerText), /repo:.* · src\/queue_service\/admission\.py/);
    assert.deepEqual(await target.$eval(`${scope} .ca-evidence-source-path`, node => {
      const style = getComputedStyle(node);
      return [style.borderLeftStyle, style.borderLeftWidth, style.borderLeftColor];
    }), ['solid', '2px', 'rgb(215, 224, 228)']);
    assert.equal(target.url(), before, 'Expanding a locator stays in the current reader');
    await target.keyboard.press('Space');
    assert.equal(await target.$eval(selector, node => node.getAttribute('aria-expanded')), 'false');
    assert.equal(await target.$eval(selector, node => node.getAttribute('aria-label')), name);
  };
  await page.setViewport({ width: 1280, height: 900 });
  await page.emulateMediaFeatures([{ name: 'prefers-reduced-motion', value: 'no-preference' }]);
  // Both experiences share one process. Corpus failures cannot hide reusable
  // definitions, and switching back retains the selected publication.
  await page.goto(new URL('/semantic-areas/', url).href);
  await page.waitForSelector('.area-card');
  const areaIds = await page.evaluate(async () => {
    const response = await window.fixtureFetch('/api/design-explorer/semantic-areas');
    if (!response.ok) throw new Error(`Area catalog failed: ${response.status}`);
    return (await response.json()).areas.map(area => area.id);
  });
  assert.ok(areaIds.length > 0);
  assert.deepEqual(await page.$$eval('.area-card', nodes => nodes.map(node => node.dataset.areaId)), areaIds);
  await page.goto(new URL('/semantic-areas/explorer/?area=area:architecture', url).href);
  await page.waitForSelector('.node[data-node-id="architecture:architectural-participants:role-and-scope"]');
  await page.goto(url);
  await page.waitForSelector('[data-perspective-id="queue-system:architecture"] h3 a');
  assert.equal(await page.$eval('.ca-snapshot-source .ca-corpus-context', node => node.textContent),
    'corpus:queue-system');
  assert.equal(await page.$eval('[data-perspective-id="queue-system:architecture"] .ca-corpus-context', node => node.textContent),
    'Version 0.2.1');
  const overviewTitle = await page.$eval('h1', node => node.textContent);
  const capturedBasis = await page.$eval('.ca-snapshot-source .ca-validation-basis', node => node.textContent);
  assert.match(capturedBasis, /Validated source: repo:corpus at [0-9a-f]{40}/);
  assert.match(capturedBasis, /Recorded validation: pass/);
  assert.match(await page.$eval('.ca-snapshot-status', node => node.textContent), /Graph buildCompleteLast recorded validationPass/);
  const perspectiveCard = await page.$('[data-perspective-id="queue-system:architecture"]');
  const perspectiveHref = await perspectiveCard.$eval('h3 a', node => node.href);
  assert.ok(await page.evaluate(() => matchMedia('(hover: hover)').matches), 'The card hover check requires a desktop pointer');
  await perspectiveCard.hover();
  await page.waitForFunction(() => {
    const style = getComputedStyle(document.querySelector('[data-perspective-id="queue-system:architecture"]'));
    return style.cursor === 'pointer' && style.transform !== 'none' && new DOMMatrix(style.transform).m42 === -3;
  });
  const perspectiveIcon = await perspectiveCard.$('.design-explorer-area-icon');
  await Promise.all([page.waitForNavigation(), perspectiveIcon.click()]);
  assert.equal(page.url(), perspectiveHref, 'The non-text card surface opens its Perspective');
  await view("perspective");
  assert.equal(await page.$('#continuousAssuranceApp > .ca-notice-warning'), null);
  const incompleteContext = await page.evaluate(async () => {
    const { renderReading } = await import('/assets/continuous-assurance/views/reading.mjs');
    const payload = await (await window.fixtureFetch('/api/design-explorer/continuous-assurance/perspective' + window.location.search)).json();
    payload.complete = false;
    payload.diagnostics = [{ severity: 'warning', code: 'corpus.area-selection-invalid',
      subject: payload.context.area_id, message: 'The governing definition is unavailable.' }];
    const root = document.querySelector('#continuousAssuranceApp');
    renderReading(root, payload, { currentHref: () => window.location.href });
    return {
      notice: root.querySelector('.ca-notice-warning').textContent,
      diagnostic: root.querySelector('.ca-diagnostics').textContent,
      counts: [...document.querySelectorAll('nav[aria-label="Topic types"] button')].map(option => option.textContent),
      expected: payload.groups.map(group => `${group.label}${group.facets.length}`),
    };
  });
  assert.equal(incompleteContext.notice,
    'This Perspective has incomplete context. Some scopes, query results, or governing definitions were unavailable.');
  assert.match(incompleteContext.diagnostic, /The governing definition is unavailable/);
  assert.deepEqual(incompleteContext.counts, incompleteContext.expected);
  await page.reload();
  await view('perspective');
  assert.equal(await page.$('#continuousAssuranceApp > .ca-notice-warning'), null);
  const perspectiveNavigationTop = await page.$eval('nav[aria-label="Perspectives"]', node => node.getBoundingClientRect().top);
  assert.ok(await page.$eval('.design-explorer-sidebar', node => {
    const context = node.querySelector('.design-explorer-selected-context');
    const perspectives = node.querySelector('nav[aria-label="Perspectives"]');
    const kinds = node.querySelector('nav[aria-label="Topic types"]');
    return context.getBoundingClientRect().bottom <= perspectives.getBoundingClientRect().top
      && perspectives.getBoundingClientRect().bottom <= kinds.getBoundingClientRect().top;
  }), 'The workspace identifies the system, and Perspectives precede Facet kinds');
  const architectureKindCount = await page.$$eval('nav[aria-label="Topic types"] button', nodes => nodes.length);
  await enter('nav[aria-label="Perspectives"] a[href*="domain"]');
  await view('perspective');
  const domainKindCount = await page.$$eval('nav[aria-label="Topic types"] button', nodes => nodes.length);
  assert.notEqual(domainKindCount, architectureKindCount, 'The two Perspectives exercise different Facet-kind counts');
  assert.equal(await page.$eval('nav[aria-label="Perspectives"]', node => node.getBoundingClientRect().top), perspectiveNavigationTop,
    'Changing Perspectives does not shift their navigation list');
  await enter('nav[aria-label="Perspectives"] a[href*="architecture"]');
  await view('perspective');
  assert.equal(await page.$eval('nav[aria-label="Perspectives"]', node => node.getBoundingClientRect().top), perspectiveNavigationTop);
  // A small independent profile qualifies H6 source headings in an inline article.
  await page.click('[data-navigation-id="architecture:subsystem"]');
  const nested = '.ca-facet-disclosure[data-facet-id="queue-system:architecture:subsystem/queue"]';
  await page.click(`${nested} > summary`);
  await page.waitForSelector(`${nested} article [aria-level="8"]`);
  assert.equal(await page.$eval(`${nested} article [aria-level="8"]`, node => node.textContent), 'Enabled');
  const facetTitle = await page.$eval(`${nested} summary h3`, node => node.textContent);
  const accessibility = await page.target().createCDPSession();
  const tree = await accessibility.send('Accessibility.getFullAXTree');
  const hasHeading = (name, level) => tree.nodes.some(node => node.role?.value === 'heading' && node.name?.value === name
    && node.properties?.some(property => property.name === 'level' && property.value.value === level));
  assert(hasHeading(facetTitle, 3));
  assert(hasHeading('Enabled', 8));
  await accessibility.detach();
  await page.click(`${nested} > summary`);
  await page.click('[data-navigation-id="architecture:decision"]');
  assert.equal(await page.$$eval('[data-facet-kind="architecture:decision"] .ca-facet-disclosure', nodes => nodes.length), 2);
  assert.equal(await page.$('#facetKindSelect, .ca-context-bar'), null);
  const perspectiveUrl = page.url();
  const facetRequests = [];
  page.on('request', request => {
    if (new URL(request.url()).pathname === '/api/design-explorer/continuous-assurance/facet') facetRequests.push(request.url());
  });
  let holdInitialArticle = true, failArticle = false, rejectedArticle = null;
  let receiveInitialArticle;
  const initialArticleRequest = new Promise(resolve => { receiveInitialArticle = resolve; });
  await page.setRequestInterception(true);
  page.on('request', request => {
    if (new URL(request.url()).pathname !== '/api/design-explorer/continuous-assurance/facet') request.continue();
    else if (holdInitialArticle) receiveInitialArticle(request);
    else if (rejectedArticle) request.respond({ status: 200, contentType: 'application/json', body: JSON.stringify(rejectedArticle) });
    else if (failArticle) request.abort('failed');
    else request.continue();
  });
  const articleResponse = page.waitForResponse(response => new URL(response.url()).pathname === '/api/design-explorer/continuous-assurance/facet');
  const articleStatus = await page.$('.ca-reading-facets > li:nth-child(2) .ca-facet-status');
  await page.focus('.ca-reading-facets > li:nth-child(2) summary');
  await page.keyboard.press('Enter');
  const pendingArticle = await initialArticleRequest;
  assert.equal(await articleStatus.evaluate(node => node.textContent), 'Loading Queue capacity choice…');
  assert.equal(await articleStatus.evaluate(node => node.closest('[aria-busy="true"]')), null);
  assert.equal(await page.$eval('.ca-reading-facets > li:nth-child(2) .ca-facet-content', node => node.getAttribute('aria-busy')), 'true');
  holdInitialArticle = false;
  await pendingArticle.continue();
  await page.waitForSelector('.ca-reading-facets > li:nth-child(2) .ca-facet-content article');
  const capturedArticle = await (await articleResponse).json();
  await checkSources(page, '.ca-reading-facets > li:nth-child(2) article');
  const mapPage = await browser.newPage();
  await mapPage.goto(new URL('/continuous-assurance/system-map/?' + new URLSearchParams({
    snapshot_id: capturedArticle.snapshot_id, focus_id: capturedArticle.id,
  }), url).href);
  await checkSources(mapPage, '.map-inspector article');
  await mapPage.close();
  assert.equal(page.url(), perspectiveUrl, 'Reading a Facet stays on the Perspective');
  assert.equal(await page.$eval('.ca-reading-facets > li:nth-child(2) details', node => node.open), true);
  assert.equal(await page.$('.ca-facet-content .ca-reading-aspects'), null);
  assert.equal(await page.$$eval('h1', nodes => nodes.length), 1, 'The disclosure already displays the Facet title');
  assert.match(await page.$eval('.ca-facet-content article', node => node.textContent), /Rationale/);
  assert.equal(await articleStatus.evaluate(node => node.isConnected && node.textContent), 'Queue capacity choice loaded.');
  assert.equal(await articleStatus.evaluate(node => node.closest('.ca-facet-content')), null);
  assert.equal(await articleStatus.evaluate(node => getComputedStyle(node).clipPath), 'inset(50%)',
    'The persistent announcement does not add a visible status row to the article');
  assert.equal(await page.$eval('.ca-reading-facets > li:nth-child(2) summary h3', node => node.textContent), 'Queue capacity choice');
  assert.equal(await page.$('.ca-facet-content article h2'), null);
  assert.ok(await page.$$eval('.ca-facet-content article h5', nodes => nodes.some(node => node.textContent === 'Rationale')));
  assert.equal(await page.$eval('.ca-facet-content article', node => document.getElementById(node.getAttribute('aria-labelledby')).textContent), 'Queue capacity choice');
  const inlineDiagram = await page.$eval('.ca-facet-reading-links a[href*="diagram_id="]', node => node.href);
  const diagramPage = await browser.newPage();
  await diagramPage.goto(inlineDiagram);
  const inlineFrame = await diagramPage.waitForSelector('.ca-reading-diagram iframe');
  await (await inlineFrame.contentFrame()).waitForSelector('svg');
  await diagramPage.close();
  assert.equal(facetRequests.length, 1, 'Closed Facets do not request their articles');
  const rationaleLink = await page.$('.ca-facet-content article a[href*="/facet/"][href*="#"]');
  assert.equal(await rationaleLink.evaluate(node => node.textContent), 'Back to rationale');
  assert.equal(new URL(await rationaleLink.evaluate(node => node.href)).pathname, '/continuous-assurance/facet/');
  await rationaleLink.click();
  assert.equal(page.url(), perspectiveUrl, 'An article fragment stays within its inline Facet');
  assert.equal(await page.evaluate(() => document.activeElement.textContent), 'Rationale');

  // A transport error stays local to the unopened Facet and can be retried.
  failArticle = true;
  await page.click('.ca-reading-facets > li:first-child summary');
  await page.waitForSelector('.ca-inline-facet-error');
  assert.match(await page.$eval('.ca-reading-facets > li:first-child .ca-facet-status', node => node.textContent), /could not be loaded/);
  assert.ok(await page.$('.ca-reading-facets > li:nth-child(2) article'), 'The already loaded article remains readable');
  failArticle = false;
  const firstFacetId = await page.$eval('.ca-reading-facets > li:first-child details', node => node.dataset.facetId);
  // A response from another view, Facet, or capture must not replace this article.
  for (const mismatch of [{ view: 'perspective' }, { id: capturedArticle.id }, { snapshot_id: 'older-snapshot' }]) {
    rejectedArticle = { ...capturedArticle, id: firstFacetId, ...mismatch };
    const rejectedResponse = page.waitForResponse(response => new URL(response.url()).pathname === '/api/design-explorer/continuous-assurance/facet');
    await page.click('.ca-inline-facet-error button');
    await rejectedResponse;
    await page.waitForSelector('.ca-inline-facet-error');
    assert.match(await page.$eval('.ca-inline-facet-error', node => node.textContent), /The service returned a different topic/);
    assert.equal(await page.$('.ca-reading-facets > li:first-child article'), null);
  }
  rejectedArticle = null;
  await page.click('.ca-inline-facet-error button');
  await page.waitForSelector('.ca-reading-facets > li:first-child article');
  const articleIds = await page.$$eval('.ca-facet-disclosure [id]', nodes => nodes.map(node => node.id));
  assert.equal(new Set(articleIds).size, articleIds.length, 'Open Facets have distinct heading anchors');
  assert.equal(facetRequests.length, 6);
  await page.click('.ca-reading-facets > li:first-child summary');
  assert.equal(await page.$('#perspective-tab-connections'), null);
  await page.click('[data-navigation-id="architecture:subsystem"]');
  assert.equal(await page.$eval('.ca-reading-kind', node => node.dataset.facetKind), 'architecture:subsystem');
  await page.setViewport({ width: 390, height: 844 });
  assert.ok(await page.$eval('.ca-reading-header', header => {
    const title = header.querySelector('h1').getBoundingClientRect();
    const action = header.querySelector('.ca-action-link').getBoundingClientRect();
    return action.top >= title.bottom && title.right <= innerWidth;
  }), 'The phone header keeps the map action below the readable title');
  await page.click('.design-explorer-navigation-toggle');
  await page.click('[data-navigation-id="architecture:decision"]');
  assert.equal(await page.$eval('.design-explorer-navigation-toggle', node => node.getAttribute('aria-expanded')), 'false');
  assert.equal(await page.$eval('.ca-reading-kind h2', node => node === document.activeElement), true);
  await page.keyboard.press('Tab');
  assert.equal(await page.$eval('.ca-reading-facets summary', node => node === document.activeElement), true);
  assert.equal(await page.$eval('.ca-reading-facets > li:nth-child(2) details', node => node.open), true);
  assert.equal(facetRequests.length, 6, 'Returning to a kind reuses its loaded articles');
  await page.click('.ca-reading-facets > li:nth-child(2) .ca-evidence-source-toggle');
  assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
  await page.setViewport({ width: 1280, height: 900 });
  // Retained open topics load on return; collapsed topics stay unloaded.
  await page.reload();
  await view('perspective');
  await page.waitForSelector('.ca-reading-facets > li:nth-child(2) article');
  assert.equal(facetRequests.length, 7, 'Only the restored open article is loaded');
  await page.screenshot({ path: "/tmp/def-611-perspective.png", fullPage: true });
  await enter('[data-facet-kind="architecture:decision"] .ca-reading-facets > li:nth-child(2) .ca-facet-page-link');
  await view("facet");
  await checkSources(page, '.ca-aspect-content');
  assert.equal(await page.$eval(".ca-reading-header h1", node => node.textContent), "Queue capacity choice");
  const selectedFacet = page.url();
  const referenceProbe = await page.evaluate(async () => {
    const { referencedBy } = await import('/assets/continuous-assurance/views/references.mjs');
    const record = (source, target) => ({ category: 'content-reference', reference: { source, target } });
    const payload = { id: 'topic', aspects: [{ id: 'section' }], complete: false,
      connections: [record('source', 'topic'), record('source', 'section'), record('other', 'section'), record('topic', 'elsewhere')],
      endpoints: [{ id: 'source', label: 'Source topic', href: location.pathname + location.search }, { id: 'other', label: 'Source section' }] };
    const disclosure = referencedBy(payload); document.querySelector('main').append(disclosure); disclosure.open = true;
    const result = { text: disclosure.innerText, href: disclosure.querySelector('a').href, count: disclosure.querySelectorAll('li').length };
    disclosure.remove();
    result.empty = referencedBy({ ...payload, complete: true, connections: [] });
    return result;
  });
  assert.match(referenceProbe.text, /Referenced by \(at least 2\).*Source topic.*Source section.*more references may exist/s);
  assert.equal(referenceProbe.count, 2); assert.equal(referenceProbe.href, selectedFacet); assert.equal(referenceProbe.empty, null);
  await enter('[data-design-explorer-theme-link="semantic-areas"]');
  await page.waitForSelector('.area-card');
  assert.equal(new URL(page.url()).pathname, '/semantic-areas/');
  await enter('[data-design-explorer-theme-link="continuous-assurance"]');
  await view('facet');
  assert.equal(page.url(), selectedFacet);
  assert.equal(await page.$('#reading-tab-connections, .ca-reading-aspects'), null);
  assert.equal(await page.$eval('.ca-aspect-outline', node => node.textContent.includes('Relationships')), false);
  assert.equal(await page.$eval('.ca-aspect-content', node => [...node.querySelectorAll(':scope > h2')].some(h => h.textContent === 'Relationships')), false);
  assert.equal(await page.$eval('.ca-reading-header .ca-action-link', node => node.textContent), 'Show in design graph');
  assert.equal(await page.$eval('.ca-reading-title .ca-kicker', node => node.textContent), 'Topic · Decision');
  const relationshipAnchor = await page.$eval('.ca-relationship-location', node => node.id);
  assert.equal(await page.$eval('.ca-relationship-location', node => node.hidden), true);
  await page.goto(selectedFacet + '#' + relationshipAnchor);
  // Revealing the fragment is synchronous; scrolling and focus wait for a frame.
  await page.waitForFunction(() => {
    const target = document.querySelector('.ca-relationship-location');
    return target && !target.hidden && target === document.activeElement;
  });
  assert.equal(await page.$eval('.ca-relationship-location', node => node === document.activeElement), true);
  assert.equal(await page.$eval('.ca-relationship-location a', node => new URL(node.href).searchParams.get('focus_id')),
    new URL(selectedFacet).searchParams.get('facet_id'));
  await page.goto(selectedFacet);
  await view('facet');
  // Exercise severity, prose links, and cross-Aspect sources with a real page payload;
  // only the browser's copy receives these additional display cases.
  await page.evaluate(async () => {
    const { renderReading } = await import("/assets/continuous-assurance/views/reading.mjs");
    const route = window.location.pathname.replace("/continuous-assurance/", "/api/design-explorer/continuous-assurance/").replace(/\/$/, "");
    const payload = await (await window.fixtureFetch(route + window.location.search)).json();
    const localSource = payload.aspects[0].evidence.find(item => item.content.source === 'local-files');
    payload.aspects.push({ ...payload.aspects[0], label: 'Alternate capacity', evidence: [{
      ...localSource, content: { ...localSource.content, title: 'API configuration',
        path: 'src/api/settings.py', lines: { start: 1, end: 1 } },
    }] });
    const original = new DOMParser().parseFromString(payload.article.html, 'text/html');
    const link = original.querySelector('a[data-source-reference]');
    original.querySelector('h2').insertAdjacentHTML('afterend', `<p>See ${link.outerHTML} for the retry rule.</p>`);
    // Evidence only in a removed table must not disambiguate visible filenames.
    const hiddenSource = { ...localSource.content, path: 'removed/' + localSource.content.path.split('/').at(-1) };
    const removed = original.createElement('p');
    const removedLink = original.createElement('a');
    removedLink.dataset.sourceReference = JSON.stringify(hiddenSource);
    removedLink.textContent = 'Removed evidence'; removed.append(removedLink);
    const relationships = [...original.querySelectorAll('h2')].find(h => h.textContent.toLowerCase() === 'relationships');
    relationships.after(removed);
    payload.article.html = original.body.innerHTML;
    payload.complete = false;
    payload.lens_diagnostics = [{ severity: 'warning', code: 'reader.lenses-unavailable', message: 'Hidden question warning' }];
    payload.diagnostics = [
      { severity: "error", code: "corpus.test-error", message: "Blocking finding", location: payload.source_location },
      { severity: "warning", code: "corpus.test-warning", message: "Advisory finding" },
    ];
    renderReading(document.querySelector("#continuousAssuranceApp"), payload, { currentHref: () => window.location.href });
  });
  assert.doesNotMatch(await page.$eval('main', node => node.innerText), /Hidden question warning|displayed counts are not exhaustive/);
  assert.match(await page.$eval('.ca-notice', node => node.innerText), /Show in design graph/);
  assert(await page.$('.ca-diagnostic-error .ca-diagnostic-severity'));
  assert(await page.$('.ca-diagnostic-warning .ca-diagnostic-severity'));
  assert(await page.$eval('.ca-diagnostics summary', node => node.textContent.includes("1 error · 1 warning")));
  assert(await page.$eval('.ca-diagnostic-error .ca-source-location', node => node.textContent.includes("repo:corpus") && node.textContent.includes("queue-capacity.md")));
  await page.focus("#reading-tab-article");
  await page.keyboard.press("End");
  assert.equal(await page.$eval("#reading-tab-source", node => node.getAttribute("aria-selected")), "true");
  for (const summary of await page.$$('.ca-source-disclosure summary')) {
    await summary.focus();
    await page.keyboard.press('Enter');
  }
  await checkSources(page, '.ca-source-panel', [
    'admission.py · lines 1–2', 'queue_service/settings.py', 'api/settings.py · line 1',
  ]);
  await page.click("#reading-tab-article");
  assert.equal(await page.$$eval('.ca-aspect-content a[data-source-reference][href]', nodes => nodes.length), 0);
  assert.equal(await page.$eval('.ca-evidence-source-inline', node => getComputedStyle(node).display), 'inline');
  assert.equal(await page.$eval('.ca-evidence-source-inline', node => {
    const paragraph = node.closest('p');
    const range = document.createRange();
    range.selectNodeContents(paragraph.firstChild);
    const start = range.getBoundingClientRect().top;
    range.selectNodeContents(paragraph.lastChild);
    return range.getBoundingClientRect().top === start;
  }), true, 'A source reference in running prose keeps the sentence on one line when it fits');
  assert.equal(await page.$$eval("h1", nodes => nodes.length), 1);
  assert.equal(await page.$$eval(".ca-aspect-content pre", nodes => nodes.filter(n => !n.textContent.trim()).length), 0);
  assert(await page.$('.ca-aspect-outline > ol > li > a'));
  assert(await page.$$eval('.ca-aspect-outline a', links => links.every(link =>
    document.getElementById(decodeURIComponent(new URL(link.href).hash.slice(1))))),
    'Every visible outline link targets a retained heading');
  assert.equal(await page.$eval('.ca-aspect-outline > ol', node => getComputedStyle(node).listStyleType), 'decimal');
  assert.equal(await page.$eval('.ca-aspect-outline > ol > li > ol', node => getComputedStyle(node).listStyleType), 'lower-alpha');
  await page.screenshot({ path: "/tmp/def-611-facet.png", fullPage: true });
  await enter('.ca-aspect-content a[href*="source-document"][href*="#"]');
  await view("source-document");
  await page.waitForFunction(() => document.activeElement?.textContent === "Zebra first");
  assert.deepEqual(await page.$$eval('.ca-aspect-outline > ol > li > a', nodes => nodes.map(node => node.textContent)), ['Supporting notes']);
  assert.deepEqual(await page.$$eval('.ca-aspect-outline > ol > li > ol > li > a', nodes => nodes.map(node => node.textContent)), ['Zebra first', 'Alpha later']);
  assert.equal(await page.$$eval('.ca-aspect-outline [data-heading-level="3"]', nodes => nodes.length), 0);
  assert.equal(await page.$$eval('.ca-aspect-outline [data-heading-level="4"]', nodes => nodes.length), 0);
  assert(await page.$('.ca-aspect-content h4'));
  await page.click('.ca-aspect-outline ol ol li:nth-child(2) a');
  await page.waitForFunction(() => document.activeElement?.textContent === 'Alpha later');
  assert.equal(await page.evaluate(() => window.readerAttack), undefined);
  assert(await page.$eval('.ca-aspect-content', node => node.textContent.includes('Deployment overview')));
  assert.equal(await page.$eval('.ca-aspect-content', node => node.textContent.includes('suppressedInline')), false);
  assert(await page.$$eval('.ca-aspect-content a[href*="diagram_id="]', nodes => nodes.some(node => node.textContent === 'Request flow')));
  assert.equal(await page.$$eval('a[href^="javascript:"]', nodes => nodes.length), 0);
  assert(await page.$(".ca-origin-strip a"));
  await page.click("#reading-tab-source");
  assert(await page.$eval(".ca-source-panel", node => node.textContent.includes("repo:corpus · reading.md")));
  await page.click("#reading-tab-supporting");
  await enter('a[href*="diagram_id="]');
  await view("diagram");
  assert.equal(await page.$(".ca-context-bar"), null);
  await page.waitForSelector(".ca-reading-diagram iframe");
  assert.equal(await page.$eval(".ca-reading-diagram iframe", node => node.getAttribute("sandbox")), "");
  const frame = await (await page.$(".ca-reading-diagram iframe")).contentFrame();
  await frame.waitForSelector("svg");
  assert(await frame.$eval("meta[http-equiv]", node => node.content.includes("default-src 'none'")));
  await page.click('input[aria-label="Diagram zoom"]');
  await page.click(".ca-reading-diagram-tools button");
  assert.equal(await page.$eval(".ca-reading-diagram", node => node.style.height), "100%");
  await page.screenshot({ path: "/tmp/def-611-diagram.png", fullPage: true });
  // A stale deep link recovers to the same selected model after Reload.
  const stale = page.url();
  await page.goto(url);
  await page.waitForSelector(".ca-snapshot-status");
  const response = await page.evaluate(async () => {
    const result = await window.fixtureFetch('/api/design-explorer/reload', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: '{}' });
    return { status: result.status, body: await result.json() };
  });
  await page.reload();
  await page.waitForSelector('.ca-snapshot-status');
  if (!['success', 'revision-mismatch'].includes(reloadResult)) {
    assert.equal(response.status, 503);
    assert.equal(response.body.error.code, 'reload-failed');
    assert.equal(await page.$eval('.ca-snapshot-source .ca-validation-basis', node => node.textContent), capturedBasis);
    if (reloadResult === 'invalid-corpus') {
      assert.match(response.body.error.message, /corpus.input-selection-invalid:.*requires a supported layout/);
    } else if (reloadResult === 'candidate-change') {
      assert.match(response.body.error.message, /lifecycle.qualification-stale/);
    }
    await page.goto(stale);
    await view('diagram');
    assert(await page.$('.ca-reading-diagram iframe'));
    await page.goto(new URL('/semantic-areas/', url).href);
    await page.waitForSelector('.area-card');
    assert.deepEqual(await page.$$eval('.area-card', nodes => nodes.map(node => node.dataset.areaId)), areaIds);
    await page.goto(url);
    await page.waitForSelector('.ca-snapshot-status');
  } else {
    assert.equal(response.status, 200);
    if (reloadResult === 'revision-mismatch') {
      assert.match(await page.$eval('#continuousAssuranceApp', node => node.textContent), /design-explorer.qualification-stale/);
    }
    await page.goto(stale);
    await page.waitForFunction(title => document.querySelector("h1")?.textContent === title, {}, overviewTitle);
    assert.equal(new URL(page.url()).search, "");
    assert.match(await page.$eval('#continuousAssuranceApp', node => node.textContent), /That snapshot is no longer active/);
    await enter('[data-design-explorer-theme-link="semantic-areas"]');
    await page.waitForSelector('.area-card');
    await enter('[data-design-explorer-theme-link="continuous-assurance"]');
    await page.waitForFunction(title => document.querySelector("h1")?.textContent === title, {}, overviewTitle);
    assert.equal(new URL(page.url()).search, "");
    assert.doesNotMatch(await page.$eval('#continuousAssuranceApp', node => node.textContent), /That snapshot is no longer active/);
  }
  await page.evaluate(async () => {
    const { renderSnapshot } = await import("/assets/continuous-assurance/views/snapshot.mjs");
    const payload = await (await window.fixtureFetch("/api/design-explorer/continuous-assurance/system")).json();
    delete payload.reading;
    payload.reading_diagnostics = [{ code: "reader.navigation-unavailable", severity: "error", message: "Navigation is unavailable. Reload to retry." }];
    renderSnapshot(document.querySelector("#continuousAssuranceApp"), payload);
  });
  assert.equal(await page.$(".ca-page-header button"), null);
  assert(await page.$eval('#continuousAssuranceApp', node => node.textContent.includes("reader.navigation-unavailable")));
  assert.deepEqual(errors, []);
} finally {
  await browser.close();
}
