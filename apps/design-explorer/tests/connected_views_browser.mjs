// Exercise the composed application with real captured corpus data. A request
// interception supplies a transient network failure to qualify pagination retry.
// A final component exercise injects page qualifications into real page shapes
// to check diagnostic-only incompleteness and cumulative pagination disclosure.
// Independent profile heading accessibility is covered by the captured-reader scenario.
import { openExplorer, fixtureResponse } from "./browser_session.mjs";
import assert from "node:assert/strict";
import { launch } from "puppeteer";

const [url, launchFile, executablePath] = process.argv.slice(2);
const reloadTimeout = Number(process.env.DESIGN_EXPLORER_RELOAD_TIMEOUT_MS);
assert(Number.isFinite(reloadTimeout) && reloadTimeout > 0);
const browser = await launch({ executablePath, headless: true,
  args: ["--disable-background-networking"] });
try {
  const page = await browser.newPage();
  await openExplorer(page, launchFile);
  const errors = [];
  page.on("pageerror", error => errors.push(error.message));
  const enter = async (selector, options) => Promise.all([page.waitForNavigation(options), page.click(selector)]);
  const view = async name => page.waitForSelector(`#continuousAssuranceApp[data-reader="corpus"][data-view="${name}"][aria-busy="false"]`);
  await page.setViewport({ width: 1280, height: 900 });
  await page.goto(url);
  await page.waitForSelector('[data-perspective-id="perspective:domain"] h3 a');
  const overviewTitle = await page.$eval('h1', node => node.textContent);
  await enter('[data-perspective-id="perspective:domain"] h3 a');
  await view("perspective");
  await page.click('[data-navigation-id="domain:required-capabilities"]');
  await page.click('.ca-facet-disclosure > summary');
  await page.waitForSelector('.ca-facet-page-link');
  await enter('[data-facet-kind="domain:required-capabilities"] .ca-facet-page-link');
  await view("facet");
  assert.equal(await page.$('#reading-tab-connections, .ca-lens-actions'), null);
  const facetUrl = page.url();
  const facet = await page.evaluate(async () => {
    const payload = await (await window.fixtureFetch('/api/design-explorer/continuous-assurance/facet' + location.search)).json();
    const { rememberOrigin } = await import('/assets/continuous-assurance/state.mjs');
    rememberOrigin({ targetId: payload.id, originHref: location.href, originLabel: payload.label, predicate: 'navigation' });
    return payload;
  });
  const directLens = new URL('/continuous-assurance/connected-model/', url);
  directLens.search = new URLSearchParams({ snapshot_id: facet.snapshot_id, focus_id: facet.id, lens_id: 'how-is-this-realized' });
  await page.goto(directLens.href);
  await view("connected-model");
  assert(await page.$$eval('.ca-connection-controls a', nodes => nodes.every(node => node.classList.contains('ca-action-secondary'))));
  assert(await page.$eval('.ca-connection-controls a', node => getComputedStyle(node).backgroundColor !== getComputedStyle(document.querySelector('.ca-connected-reading > button')).backgroundColor));
  assert.equal(await page.$eval('.ca-reading-header h1', node => node.textContent), "How is this realized?");
  const claim = await page.$eval('[data-category="relationship-claim"]', node => node.textContent);
  assert(claim.includes("contributes to") && claim.includes("does not establish delivery"));
  assert(!claim.includes("repo:corpus") && claim.includes("subsystem-design/local-capabilities/example.md"));
  await page.click('[data-category="relationship-claim"] .ca-source-disclosure > summary');
  assert(await page.$eval('[data-category="relationship-claim"] pre', node => node.textContent.includes("desk.py") && node.textContent.includes("1111111111111111111111111111111111111111")));
  assert.equal(await page.$eval('[data-category="relationship-claim"] .ca-source-disclosure strong', node => node.textContent), "Independent claim benchmark");
  await enter('nav[aria-label="Connection detail"] a[href*="aggregate=true"]');
  await view("connected-model");
  await page.click('.ca-connection-supports > summary');
  assert(await page.$('[data-category="derived"] [data-category="relationship-claim"]'));
  assert(await page.$eval('[data-category="derived"]', node => node.textContent.includes("supporting relationships")));
  await page.evaluate(() => { document.activeElement?.blur(); window.scrollTo(0, 0); });
  await page.screenshot({ path: "/tmp/def-612-lens.png", fullPage: true });
  await enter('.ca-origin-strip a');
  await view("facet");
  assert.equal(page.url(), facetUrl);
  await page.goto(new URL(facet.aspects[0].connections_href, url).href);
  await view("facet-connection");
  assert(await page.$('nav[aria-label="Connection categories"] a[href*="direction=incoming"]'));
  const snapshotId = await page.$eval('#continuousAssuranceApp', node => node.dataset.snapshotId);
  const query = new URLSearchParams({ snapshot_id: snapshotId,
    focus_id: "perspective:domain:domain-participants/example:role-and-contribution", category: "references", direction: "incoming" });
  await page.goto(new URL('/continuous-assurance/facet-connection/?' + query, url).href);
  await view("facet-connection");
  assert(await page.$('[data-category="content-reference"]'));
  assert.equal(await page.$('[data-category="relationship-claim"]'), null);
  await page.evaluate(() => { document.activeElement?.blur(); window.scrollTo(0, 0); });
  await page.screenshot({ path: "/tmp/def-612-references.png", fullPage: true });
  query.set("focus_id", "perspective:state-management"); query.set("category", "all"); query.set("direction", "both"); query.set("limit", "1");
  await page.goto(new URL('/continuous-assurance/facet-connection/?' + query, url).href);
  await view("facet-connection");
  assert.equal(await page.$$eval('.ca-relationship-list > article', nodes => nodes.length), 1);
  assert(await page.$eval('.ca-connection-progress', node => node.textContent.includes("next page")));
  await page.click('.ca-connected-reading > button');
  await page.waitForFunction(() => document.querySelectorAll('.ca-relationship-list > article').length === 2);
  // Error and retry retain the first pages; the response remains selected by the
  // same cursor. Browser interception supplies a transient transport failure.
  await page.setRequestInterception(true);
  const failNext = request => {
    if (request.url().includes('/facet-connection?') && request.url().includes('cursor=')) request.abort();
    else request.continue();
  };
  page.on('request', failNext);
  await page.click('.ca-connected-reading > button');
  await page.waitForFunction(() => document.querySelector('.ca-connection-progress').textContent.includes('could not reach'));
  assert.equal(await page.$$eval('.ca-relationship-list > article', nodes => nodes.length), 2);
  await page.setRequestInterception(false); page.off('request', failNext);
  await page.click('.ca-connected-reading > button');
  await page.waitForFunction(() => document.querySelectorAll('.ca-relationship-list > article').length === 3);
  await page.setViewport({ width: 390, height: 844 });
  assert(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth));
  await page.evaluate(() => { document.activeElement?.blur(); window.scrollTo(0, 0); });
  await page.screenshot({ path: "/tmp/def-612-mobile.png", fullPage: true });
  const stale = page.url();
  await page.goto(url);
  const replacement = await fixtureResponse(page, new URL('/api/design-explorer/reload', url), {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: '{}',
  });
  assert.equal(replacement.status, 200);
  await page.goto(stale);
  await page.waitForFunction(title => document.querySelector('h1')?.textContent === title, {}, overviewTitle);
  // Use current captured API data, then vary only response qualifications at
  // the browser seam. This does not manufacture a compiler acceptance case.
  const coverage = await page.evaluate(async systemSearch => {
    const { renderReading } = await import('/assets/continuous-assurance/views/reading.mjs');
    const systemUrl = new URL('/api/design-explorer/continuous-assurance/system', window.location.origin);
    systemUrl.search = systemSearch;
    const status = await (await window.fixtureFetch(systemUrl)).json();
    const apiUrl = new URL('/api/design-explorer/continuous-assurance/facet-connection', window.location.origin);
    apiUrl.search = new URLSearchParams({ snapshot_id: status.snapshot_id, focus_id: 'perspective:state-management', limit: '1' });
    const base = await (await window.fixtureFetch(apiUrl)).json();
    const root = document.getElementById('continuousAssuranceApp');
    const diagnostic = { code: 'corpus.graph-identity-conflict', severity: 'error', owner: 'corpus', message: 'Ambiguous supporting Aspect was withheld.' };
    const services = { currentHref: () => window.location.href, currentApiHref: apiUrl.pathname + apiUrl.search,
      apiHrefWithCursor: (_, cursor) => cursor, handleApiError: () => false };
    const results = [];
    for (const view of ['facet-connection', 'connected-model']) {
      const payload = structuredClone(base);
      const result = payload.connection_result;
      result.complete = false; result.truncated = false; result.unavailable_perspectives = [];
      result.next_cursor = null; result.has_more = false; result.diagnostics = [diagnostic];
      payload.complete = false; payload.diagnostics = [diagnostic]; payload.view = view;
      if (view === 'connected-model') {
        payload.lens_result = { ...result, state: 'matched', missing_predicates: [], lens: { id: 'how-is-this-realized', title: 'How is this realized?' } };
        delete payload.connection_result;
      }
      renderReading(root, payload, services);
      results.push({ notice: root.querySelector('.ca-connection-progress').textContent,
        hidden: root.querySelector('.ca-connected-reading > button').hidden });
    }
    const first = structuredClone(base);
    first.connection_result.next_cursor = 'second'; first.connection_result.diagnostics = [];
    first.diagnostics = []; first.complete = false;
    const second = structuredClone(first);
    second.connection_result.next_cursor = 'third'; second.diagnostics = [diagnostic];
    const third = structuredClone(first);
    third.connection_result.next_cursor = null; third.connection_result.complete = true; third.complete = true;
    const pages = [second, third];
    renderReading(root, first, { ...services, fetchPage: async () => pages.shift() });
    const more = root.querySelector('.ca-connected-reading > button');
    for (let i = 0; i < 2; i++) {
      more.click();
      await new Promise(resolve => setTimeout(resolve, 0));
    }
    return { results, notice: root.querySelector('.ca-connection-progress').textContent,
      hidden: more.hidden, records: root.querySelectorAll('.ca-relationship-list > article').length,
      retained: root.textContent.includes(diagnostic.message),
      copies: root.textContent.split(diagnostic.message).length - 1 };
  }, new URL(url).search);
  for (const result of coverage.results) assert(result.notice.includes('incomplete') && result.hidden);
  assert(coverage.retained && coverage.hidden && coverage.notice.includes('incomplete'));
  assert.equal(coverage.records, 3); assert.equal(coverage.copies, 1);
  assert.deepEqual(errors, []);
} finally {
  await browser.close();
}
