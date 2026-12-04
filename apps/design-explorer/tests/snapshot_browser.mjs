// Exercise snapshot rendering, header identity, appearance persistence and contrast,
// tab titles, reloads, author-reported claims, and stale-qualification disclosure.
// The Python smoke suite supplies a temporary corpus and the real Design Explorer server.
import { openExplorer, fixtureResponse } from "./browser_session.mjs";
import assert from "node:assert/strict";
import { launch } from "puppeteer";

const [url, launchFile, executablePath, outcome, expectedAhead, expectedVerification] = process.argv.slice(2);
const browser = await launch({ executablePath, headless: true,
  args: ["--disable-background-networking"] });
try {
  const page = await browser.newPage();
  await openExplorer(page, launchFile);
  await page.setViewport({ width: 1280, height: 900 });
  // Hold the overview response so the real loading layout can be measured before it disappears.
  let pendingOverview;
  await page.setRequestInterception(true);
  const holdOverview = request => {
    if (new URL(request.url()).pathname === "/api/design-explorer/continuous-assurance/system") pendingOverview = request;
    else request.continue();
  };
  page.on("request", holdOverview);
  await page.goto(url, { waitUntil: "domcontentloaded" });
  await page.waitForFunction(() => document.querySelector(".ca-loading")?.textContent === "Opening the design graph…");
  for (const viewport of [{width: 390, height: 844}, {width: 1280, height: 900}]) {
    await page.setViewport(viewport);
    await page.waitForFunction(() => {
      const msg = document.querySelector(".ca-loading");
      const box = msg.getBoundingClientRect();
      const top = document.querySelector(".design-explorer-theme-header").getBoundingClientRect().bottom;
      return Math.abs(box.x + box.width / 2 - innerWidth / 2) <= 2
        && Math.abs(box.y + box.height / 2 - (innerHeight + top) / 2) <= 2
        && parseFloat(getComputedStyle(msg).fontSize) >= 20;
    });
  }
  await pendingOverview.continue();
  await page.setRequestInterception(false);
  page.off("request", holdOverview);

  await page.waitForSelector(".ca-snapshot-status");
  assert.equal(await page.$eval('html', node => node.dataset.appearance), 'dark');
  const darkBackground = await page.$eval('body', node => getComputedStyle(node).backgroundColor);
  await page.focus('#designExplorerAppearance');
  await page.keyboard.press('Enter');
  assert.equal(await page.$eval('html', node => node.dataset.appearance), 'light');
  assert.notEqual(await page.$eval('body', node => getComputedStyle(node).backgroundColor), darkBackground);
  await page.reload();
  await page.waitForSelector('.ca-snapshot-status');
  assert.equal(await page.$eval('html', node => node.dataset.appearance), 'light', 'Reload restores the choice');
  await page.click('#designExplorerAppearance');
  assert.equal(await page.$eval('html', node => node.dataset.appearance), 'dark');

  const system = await page.$eval(".ca-page-header h1", heading => heading.textContent);
  assert.equal(await page.$eval(".design-explorer-theme-brand", link => link.textContent), "Continuous AssuranceDesign Explorer");
  assert.equal(await page.$eval("#designExplorerWorkspace", node => node.textContent), system);
  assert.equal(await page.title(), `${system} · System overview · Design Explorer`);
  assert.equal(await page.evaluate(() => {
    const walker = document.createTreeWalker(document.querySelector("#continuousAssuranceApp"), NodeFilter.SHOW_TEXT);
    while (walker.nextNode()) if (walker.currentNode.textContent === "null") return true;
    return false;
  }), false);
  if (expectedVerification === "unverified") {
    assert.match(await page.$eval('#graph-diagnostics', node => node.textContent), /records a passing result, but Explorer could not verify it/);
    assert.match(await page.$eval('.ca-snapshot-status', node => node.textContent), /Inspection validationIncomplete/);
  }
  if (expectedAhead) {
    assert.match(await page.$eval('.ca-source-status', node => node.textContent), new RegExp(`${expectedAhead} commits ahead`));
    assert.match(await page.$eval('#continuousAssuranceApp', node => node.textContent), /no uncommitted changes/);
  }
  assert.equal(await page.$eval('#designExplorerWorkspace', node => node.getBoundingClientRect().width), 0);
  assert.equal(await page.$eval('.ca-snapshot-source', node => node.open), false);
  if (expectedVerification === "unverified") {
    assert.equal(await page.$eval('.ca-update-note > p', node => node.textContent), 'See Diagnostics for the reason.');
    await page.click('.ca-update-help > summary');
    assert.deepEqual(await page.$$eval('.ca-update-help p', nodes => nodes.map(node => node.textContent)),
      [`Paste this into your coding assistant. "Update the repository's design graph."`]);
    assert.ok(await page.$eval('.ca-update-help p', paragraph => {
      const text = document.createRange();
      text.selectNodeContents(paragraph);
      return text.getClientRects().length === 1;
    }), 'The update instruction and quoted prompt share one line on a desktop');
    await page.click('.ca-update-note a');
    assert(await page.$eval('#graph-diagnostics', node => node.open));
    assert.doesNotMatch(await page.$eval('.ca-snapshot-source', node => node.textContent), /observed at capture start|validation attempt|per-perspective check/i);
    assert.equal(await page.$eval('.ca-update-note', node => node.classList.contains('ca-notice-warning')), false);
  }
  await page.click('.ca-snapshot-source > summary');
  await page.click('.ca-technical-details > summary');
  await page.setViewport({ width: 390, height: 844 });
  if (expectedVerification === "unverified") {
    assert.ok(await page.$eval('.ca-update-help p', paragraph => {
      const text = document.createRange();
      text.selectNodeContents(paragraph);
      const lines = [...text.getClientRects()];
      return lines.length > 1 && lines.every(line => line.left >= 0 && line.right <= innerWidth);
    }), 'The update prompt wraps within the phone viewport');
  }
  assert.ok(await page.$eval('.ca-page-header a.ca-action-link', link => {
    const box = link.getBoundingClientRect();
    return box.top >= document.querySelector('.ca-page-header > div').getBoundingClientRect().bottom
      && box.left >= 0 && box.right <= innerWidth;
  }), 'On a phone the map link fits below the overview text');
  assert.ok(await page.$eval('.ca-snapshot-status', grid => {
    const cells = [...grid.children].map(node => node.getBoundingClientRect());
    return cells[1].left - cells[0].right === 1 && cells[2].top - cells[0].bottom === 1
      && cells[2].left === cells[0].left && cells[3].left === cells[1].left;
  }), 'Phone status cells have consistent horizontal and vertical separators');
  await page.setViewport({ width: 1280, height: 900 });
  {
    assert.equal(await page.$('#designExplorerNavigation, .design-explorer-navigation-toggle'), null);
    assert.ok(await page.$eval('.ca-page-header a.ca-action-link', link =>
      link.getBoundingClientRect().left >= document.querySelector('.ca-page-header h1').getBoundingClientRect().right
      && new URL(link.href).searchParams.has('snapshot_id')));
    const response = await fixtureResponse(page, new URL('/api/design-explorer/reload', url), {
      method: 'POST', headers: { 'Content-Type': 'application/json' }, body: '{}',
    });
    assert.equal(response.status, outcome === 'success' ? 200 : 503);
    await page.reload();
    await page.waitForSelector('.ca-snapshot-status');
    if (outcome !== 'success') {
      assert.match(response.body.error.message, /fixture reload failure/);
      // Failed preparation must preserve the active status and its recorded basis.
      const activeStatus = await page.$eval(".ca-snapshot-status", node => node.textContent);
      await page.evaluate(async () => {
        const { renderSnapshot } = await import("/assets/continuous-assurance/views/snapshot.mjs");
        const selection = new URLSearchParams(window.location.search);
        const payload = await (await window.fixtureFetch(`/api/design-explorer/continuous-assurance/system?${selection}`)).json();
        payload.replacement_attempt = { build_id: "rejected-build", loading: "complete", compilation: "partial",
          qualification: { ...payload.qualification, preparation: { ...payload.qualification.preparation,
          diagnostics: [{ severity: "error", code: "corpus.reference-unresolved", message: "Replacement lost its dependency." }],
        } } };
        renderSnapshot(document.querySelector("#continuousAssuranceApp"), payload);
      });
      const attempt = await page.$eval("section[role=alert]", node => node.textContent);
      assert(attempt.includes("Replacement was not activated"));
      assert(attempt.includes("rejected-build"));
      assert(attempt.includes("Replacement lost its dependency."));
      assert.equal(await page.$eval(".ca-snapshot-status", node => node.textContent), activeStatus);
      await page.evaluate(async () => {
        const { renderSnapshot } = await import("/assets/continuous-assurance/views/snapshot.mjs");
        const payload = await (await window.fixtureFetch('/api/design-explorer/continuous-assurance/system')).json();
        payload.snapshot_id = null;
        payload.compilation = 'partial';
        payload.availability = [];
        payload.qualification.preparation.diagnostics = [];
        payload.validation.diagnostics = [];
        payload.reading_diagnostics = [];
        delete payload.reading;
        renderSnapshot(document.querySelector('#continuousAssuranceApp'), payload);
      });
      assert.equal(await page.$eval('#graph-diagnostics summary', node => node.textContent), 'Diagnostics');
      await page.click('.ca-update-note a');
      assert(await page.$eval('#graph-diagnostics', node => node.open && node.querySelector('summary') === document.activeElement));
      assert.match(await page.$eval('#graph-diagnostics', node => node.innerText), /could not be fully opened/);
      assert.equal(await page.$eval('.ca-snapshot-source', node => node.open), false);
      assert.equal(await page.$$eval('.ca-availability-available', nodes => nodes.length), 0);
      assert.equal(await page.$$eval('.ca-availability-unavailable', nodes => nodes.length), 6);
      assert.match(await page.$eval('.ca-snapshot-status', node => node.textContent), /Graph buildPartialLast recorded validationPass/);
      // Older reports can repeat one finding across scopes and supply another only for one perspective.
      await page.evaluate(async () => {
        const { renderSnapshot } = await import("/assets/continuous-assurance/views/snapshot.mjs");
        const payload = await (await window.fixtureFetch('/api/design-explorer/continuous-assurance/system')).json();
        const report = payload.validation;
        const shared = { code: "corpus.graph-reference-unresolved", severity: "error", owner: "corpus", message: "A graph reference is missing." };
        const scoped = { ...shared, message: "The target of this connection is missing." };
        const atLine = line => ({ ...scoped, location: { repository: "repo:fixture", path: "model/links.md",
          span: { start: { line, column: 1 }, end: { line, column: 2 } } } });
        const phase = { completed: [], blocked: [] };
        report.outcome = "fail";
        report.diagnostics = [shared];
        report.perspectives = report.scope.perspectives.map((perspective, index) => ({
          perspective, scope: { perspectives: [perspective], files: [] }, compilation: "partial", coverage: "partial",
          validation: "fail", available: false, dependencies: [], blocked_dependencies: [],
          source: phase, graph: phase, diagnostics: index === 0 ? [shared, atLine(3), atLine(7)] : [shared],
        }));
        payload.source_status = { ...payload.source_status, state: "unknown", reason: "Local Git history does not contain the recorded commit." };
        payload.qualification = null;
        payload.availability = [];
        payload.reading_diagnostics = [];
        delete payload.reading;
        renderSnapshot(document.querySelector('#continuousAssuranceApp'), payload);
      });
      await page.click('.ca-update-note a');
      assert.deepEqual(await page.$$eval('#graph-diagnostics li p', nodes => nodes.map(node => node.innerText)),
        ["A graph reference is missing.", "The target of this connection is missing.", "The target of this connection is missing."]);
      assert.deepEqual(await page.$$eval('#graph-diagnostics li code', nodes => nodes.map(node => node.innerText)),
        ["model/links.md:3:1", "model/links.md:7:1"]);
      assert.equal(await page.$('.ca-perspective-card details'), null);
      await page.click('.ca-snapshot-source > summary');
      assert.match(await page.$eval('.ca-source-status', node => node.innerText), /Local Git history does not contain the recorded commit/);
    }
  }
  // Resource drift can make qualification stale even at the recorded source commit.
  // Backend integration tests cover admission; this case checks its presentation.
  const statusUrl = new URL("/api/design-explorer/continuous-assurance/system", url).href;
  const preserved = (await fixtureResponse(page, statusUrl)).body;
  preserved.validation.perspectives = []; // Layout 0.6.0 retains whole-model checks.
  const commit = (preserved.qualification?.validation || preserved.reported_validation).source_revision.commit;
  preserved.source_status = {
    observed_at: preserved.source_status.observed_at, state: "equal", working_tree: "clean",
    basis_records: ["model/source.yaml"], basis_revision: commit, head_revision: commit, ahead: 0, behind: 0,
  };
  if (preserved.qualification) preserved.qualification.preparation.diagnostics.push({ code: "design-explorer.qualification-stale", severity: "warning", owner: "corpus", message: "Validation resources have changed." });
  await page.setRequestInterception(true);
  page.on("request", request => {
    if (request.url() === statusUrl) request.respond({ status: 200, contentType: "application/json", body: JSON.stringify(preserved) });
    else request.continue();
  });
  await page.goto(url);
  await page.waitForSelector(".ca-perspective-card");
  const assertNoStaleBanner = async () => {
    const visibleText = await page.$eval('main', node => node.innerText);
    assert.doesNotMatch(visibleText, /stale qualification|Validation resources have changed/i);
  };
  await assertNoStaleBanner();
  assert.match(await page.$eval('.ca-source-status', node => node.textContent), /at the same commit/);
  await page.click('.ca-snapshot-source summary');
  assert.match(await page.$eval('.ca-snapshot-source', node => node.innerText), /Git commit used for this graph.*Local checkout/s);
  if (preserved.qualification) {
    const staleDetails = await page.evaluateHandle(() => [...document.querySelectorAll('details')]
      .find(details => details.textContent.includes('design-explorer.qualification-stale')));
    const summary = await staleDetails.$('summary');
    assert.match(await summary.evaluate(node => node.textContent), /Diagnostics/);
    await summary.click();
    assert.match(await staleDetails.evaluate(node => node.innerText), /Validation resources have changed/);
  }
  assert.equal(await page.$$eval(".ca-perspective-card", nodes => nodes.length), 6);
  const perspective = preserved.reading[0];
  await page.goto(new URL(perspective.href, url).href);
  await page.waitForSelector('[data-view="perspective"]');
  await assertNoStaleBanner();
  const detail = (await fixtureResponse(page, new URL(`/api/design-explorer/continuous-assurance/perspective?snapshot_id=${preserved.snapshot_id}&perspective_id=${encodeURIComponent(perspective.id)}`, url))).body;
  await page.goto(new URL(detail.groups[0].facets[0].href, url).href);
  await page.waitForSelector('[data-view="facet"]');
  await assertNoStaleBanner();
  await page.goto(new URL(`/continuous-assurance/system-map/?snapshot_id=${preserved.snapshot_id}`, url).href);
  await page.waitForSelector(".ca-system-map .map-center");
  await assertNoStaleBanner();
  const graphBeforeTheme = await page.$eval('#systemMapCanvas', node => node.getAttribute('viewBox'));
  for (const appearance of ['light', 'dark']) {
    await page.click('#designExplorerAppearance');
    assert.equal(await page.$eval('html', node => node.dataset.appearance), appearance);
    assert.equal(await page.$eval('#systemMapCanvas', node => node.getAttribute('viewBox')), graphBeforeTheme);
    const contrast = await page.evaluate(() => {
      const luminance = value => {
        const [r, g, b] = value.match(/[\d.]+/g).slice(0, 3).map(Number).map(c => {
          c /= 255; return c <= .04045 ? c / 12.92 : ((c + .055) / 1.055) ** 2.4;
        });
        return .2126 * r + .7152 * g + .0722 * b;
      };
      const ratio = (a, b) => (Math.max(a, b) + .05) / (Math.min(a, b) + .05);
      const ink = luminance(getComputedStyle(document.querySelector('.map-inspector')).color);
      const panel = luminance(getComputedStyle(document.querySelector('.map-inspector')).backgroundColor);
      return ratio(ink, panel);
    });
    assert(contrast >= 4.5, `Inspector text remains readable in ${appearance}: ${contrast}`);
  }
  for (const width of [1280, 900]) {
    await page.setViewport({ width, height: 900 });
    const rows = await page.$eval(".ca-system-map", map => {
      const bounds = selector => {
        const { top, bottom } = map.querySelector(selector).getBoundingClientRect();
        return { top, bottom };
      };
      return { mapTop: map.getBoundingClientRect().top, graph: bounds(".map-center"),
        controls: bounds(".map-left"), leftGrip: bounds(".divider-left"),
        inspector: bounds(".map-inspector"), rightGrip: bounds(".divider-right"), bottom: map.getBoundingClientRect().bottom };
    });
    assert.equal(rows.graph.top, rows.mapTop, "The map uses the space directly beneath the Design Explorer header");
    assert.ok(rows.graph.bottom > rows.graph.top);
    assert.equal(rows.controls.top, rows.graph.top);
    assert.deepEqual(rows.leftGrip, rows.controls);
    if (width === 1280) {
      assert.deepEqual(rows.rightGrip, rows.graph);
      assert.deepEqual(rows.inspector, rows.graph);
      assert.equal(rows.graph.bottom, rows.bottom);
    } else {
      assert.equal(rows.rightGrip.bottom - rows.rightGrip.top, 0);
      assert.ok(rows.inspector.top >= rows.graph.bottom);
      assert.ok(rows.controls.bottom >= rows.inspector.bottom);
    }
  }
  await page.setViewport({ width: 390, height: 844 });
  assert.ok(await page.$eval(".ca-system-map", node => node.getBoundingClientRect().right <= innerWidth));

  // A non-default preference proves sharing rather than two independent defaults.
  if (await page.$eval('html', node => node.dataset.appearance) !== 'light') await page.click('#designExplorerAppearance');

  // A late checkout response cannot replace the captured system identity.
  const identityPage = await browser.newPage();
  const workspaceUrl = new URL("/api/design-explorer/workspace", url).href;
  let releaseWorkspace;
  const delayedWorkspace = new Promise(resolve => { releaseWorkspace = resolve; });
  let delayWorkspace = true;
  let identityPayload = preserved;
  const identityRequests = [];
  await identityPage.setRequestInterception(true);
  identityPage.on("request", request => {
    identityRequests.push(request.url());
    if (request.url() === workspaceUrl && delayWorkspace) releaseWorkspace(request);
    else if (request.url() === statusUrl) request.respond({
      status: 200, contentType: "application/json", body: JSON.stringify(identityPayload),
    });
    else request.continue();
  });
  await identityPage.goto(url);
  await identityPage.waitForSelector(".ca-perspective-card");
  assert.equal(await identityPage.$eval("#designExplorerWorkspace", node => node.textContent), system);
  delayWorkspace = false;
  await (await delayedWorkspace).continue();
  await identityPage.waitForFunction(() => Boolean(document.getElementById("designExplorerWorkspace").title));
  assert.equal(await identityPage.$eval("#designExplorerWorkspace", node => node.textContent), system);
  assert.equal(await identityPage.title(), `${system} · System overview · Design Explorer`);

  const checkout = preserved.workspace.source_root.split(/[\\/]/).filter(Boolean).at(-1);
  identityRequests.length = 0;
  await identityPage.goto(new URL("/semantic-areas/", url).href);
  await identityPage.waitForSelector(".area-card");
  await identityPage.waitForFunction(() => Boolean(document.getElementById("designExplorerWorkspace").textContent));
  assert.equal(await identityPage.$eval("#designExplorerWorkspace", node => node.textContent), checkout);
  assert.equal(await identityPage.title(), `${checkout} · Design vocabulary · Design Explorer`);
  assert.equal(identityRequests.includes(statusUrl), false, "Definitions do not request a model snapshot");
  assert.equal(await identityPage.$eval('html', node => node.dataset.appearance), 'light', 'Reference shares the non-default preference');

  // Two system identities retain checkout context even when their labels match.
  identityPayload = { ...preserved, reading: preserved.reading.map((entry, index) => index === 0
    ? { ...entry, system: { ...entry.system, id: "system:another" } } : entry) };
  await identityPage.goto(url);
  await identityPage.waitForSelector(".ca-perspective-card");
  await identityPage.waitForFunction(() => Boolean(document.getElementById("designExplorerWorkspace").textContent));
  assert.equal(await identityPage.$eval(".ca-page-header h1", node => node.textContent), "System overview");
  assert.equal(await identityPage.$('.design-explorer-sidebar'), null, 'The overview has no sidebar to misidentify the system');
  assert.equal(await identityPage.$eval("#designExplorerWorkspace", node => node.textContent), checkout);
  assert.equal(await identityPage.title(), `${checkout} · System overview · Design Explorer`);
  await identityPage.close();
} finally {
  await browser.close();
}
