// Browser integration checks for maintained definitions with no configured corpus.
// Exercise area selection, section and definition navigation, layout, recursive fields, focus, zoom, and escaping.
import { openExplorer } from "./browser_session.mjs";
import assert from "node:assert/strict";
import { launch } from "puppeteer";
import { verifyContainmentReview } from "./semantic_area_containment_checks.mjs";
import { verifyFieldDisclosure } from "./semantic_area_field_checks.mjs";
import { verifyExplanationGraphs } from "./area_graph_checks.mjs";
import { verifyGraphRecoveryAndReading } from "./area_graph_recovery_checks.mjs";
import { verifyAreaReader, verifyPredicatePresentation } from "./area_reader_checks.mjs";
import { verifyAreaReaderLayout } from "./area_reader_layout_checks.mjs";
import { verifyNavigationShell, verifyGraphPaneDividers } from "./navigation_browser_checks.mjs";

const [baseUrl, launchFile, executablePath, screenshot] = process.argv.slice(2);
const browser = await launch({ executablePath, headless: true,
  args: ["--disable-background-networking"] });
const errors = [];
const failedRequests = [];
let page;
try {
  page = await browser.newPage();
  await openExplorer(page, launchFile);
  await page.evaluateOnNewDocument(() => {
    try { localStorage.setItem('design-explorer.appearance', 'light'); } catch {}
  });
  const requests = [];
  await page.setViewport({ width: 1600, height: 1000 });
  const enter = async selector => {
    await Promise.all([page.waitForNavigation(), page.click(selector)]);
  };
  page.on("pageerror", error => errors.push(String(error)));
  page.on("requestfailed", request => {
    const failure = { url: request.url(), error: request.failure()?.errorText };
    failedRequests.push(failure);
    // A harness timeout sends SIGINT, which exits before the catch block reports.
    console.error(`requestfailed ${JSON.stringify(failure)}`);
  });
  page.on("request", request => requests.push(new URL(request.url()).pathname));
  await verifyExplanationGraphs(page, baseUrl);
  await verifyGraphRecoveryAndReading(page, baseUrl);
  await page.goto(baseUrl);
  assert.deepEqual(await page.$$eval('[data-design-explorer-theme-link]', links => links.map(link => link.textContent)),
    ['Explore', 'Design vocabulary']);
  await enter('[data-design-explorer-theme-link="semantic-areas"]');
  assert.equal(new URL(page.url()).pathname, '/semantic-areas/');
  assert.equal(await page.$eval('[data-design-explorer-theme-link="semantic-areas"]', link => link.getAttribute('aria-current')), 'page');
  await page.waitForSelector(".area-card");
  await page.waitForFunction(() => Boolean(document.getElementById("designExplorerWorkspace").textContent));
  assert.equal(await page.$eval(".design-explorer-theme-brand", link => link.textContent), "Continuous AssuranceDesign Explorer");
  assert.equal(await page.$eval('.design-explorer-theme-brand', node => node.getAttribute('aria-label')), 'Continuous Assurance Design Explorer home');
  const checkout = await page.$eval("#designExplorerWorkspace", node => node.textContent);
  assert.equal(await page.title(), `${checkout} · Design vocabulary · Design Explorer`);
  assert.equal(await page.$('.design-explorer-sidebar, .design-explorer-navigation-toggle'), null);
  assert.equal(await page.$$eval('[href*="/semantic-areas/explorer/"]', links => links.length), 1);
  const catalog = await page.evaluate(async () => {
    const response = await window.fixtureFetch('/api/design-explorer/semantic-areas');
    if (!response.ok) throw new Error(`Area catalog failed: ${response.status}`);
    return response.json();
  });
  const areaIds = catalog.areas.map(area => area.id);
  const catalogColors = await page.$$eval('.area-card', cards => cards.map(card => [
    card.dataset.areaId, card.querySelector('.design-explorer-area-icon').style.getPropertyValue('--area-stroke'),
  ]));
  const catalogTypography = await page.evaluate(() => {
    const style = getComputedStyle(document.body);
    return { font: style.fontFamily, ink: style.color };
  });
  assert.deepEqual(await page.$$eval(".area-card", nodes => nodes.map(node => node.dataset.areaId)),
    areaIds);
  assert.match(await page.$eval("#areaCards", node => node.textContent), /topic types/);
  const vocabulary = await page.$eval('.hero', node => node.textContent);
  for (const term of ['perspective', 'semantic area', 'topics', 'sections']) assert(vocabulary.includes(term));
  const openGraph = '.split-hero a[href="/semantic-areas/explorer/"]';
  assert.equal(await page.$eval(openGraph, link => link.textContent), 'Open definition graph');
  for (const width of [390, 1600]) {
    await page.setViewport({ width, height: 1000 });
    assert(await page.$eval(openGraph, link => {
      const text = document.createRange();
      text.selectNodeContents(link);
      return text.getClientRects().length === 1 && link.getBoundingClientRect().right <= innerWidth;
    }), `The vocabulary graph action fits on one line at ${width}px`);
  }
  assert.doesNotMatch(await page.$eval('#areaCatalogStatus', node => node.textContent), /semantic areas/);
  await verifyNavigationShell(page);
  await page.screenshot({ path: screenshot.replace(/\.png$/, '-catalog.png'), fullPage: true });
  await enter('[data-area-id="area:architecture"] h3 a');
  assert.equal(new URL(page.url()).pathname, '/semantic-areas/area:architecture/');
  assert.equal(await page.$eval('#openAreaExplorer', link => link.textContent.trim()), 'Open definition graph');
  assert.deepEqual(await page.$$eval('.breadcrumb a', links => links.map(link => link.textContent)), ['Design vocabulary']);
  await page.goBack();
  await page.waitForSelector('.area-card');
  await page.goForward();
  await page.waitForFunction(() => document.querySelector("#areaDefinition")?.textContent.includes("Competency questions"));
  await enter('.breadcrumb a');
  await page.waitForSelector('.area-card');
  await enter('[data-area-id="area:architecture"] h3 a');
  await page.waitForFunction(() => document.querySelector("#areaDefinition")?.textContent.includes("Competency questions"));
  assert.ok((await page.$eval("#areaDefinition", node => node.textContent))
    .includes(catalog.areas.find(area => area.id === 'area:architecture').version));
  assert.equal(requests.includes("/api/design-explorer/problems"), false);
  assert.equal(await page.$$eval("#areaDefinition .source-card, #areaSource", nodes => nodes.length), 0);
  await verifyAreaReader(page, catalog.areas.find(area => area.id === 'area:architecture'), screenshot);
  await verifyAreaReaderLayout(page, catalog.areas.find(area => area.id === 'area:architecture'));
  // Both kind links keep the reading page open and select their node in a new tab.
  for (const selector of [".area-reader-article-header .area-reader-explorer a", ".area-reader-aspect .area-reader-explorer a"]) {
    const href = await page.$eval(selector, node => node.href);
    const destination = new URL(href);
    const opened = browser.waitForTarget(target => target.url() === href);
    await page.click(selector);
    const tab = await (await opened).page();
    await tab.waitForFunction(id => document.querySelector("#inspector")?.textContent.includes(id), {}, destination.searchParams.get("node"));
    assert.equal(await tab.evaluate(() => window.opener), null);
    assert.equal(new URL(page.url()).pathname, "/semantic-areas/area:architecture/");
    await tab.close();
  }
  await page.goto(`${baseUrl}/semantic-areas/area:domain/`);
  await page.waitForSelector(".definition-field-structure");
  await page.click(".area-reader-fields > summary");
  await verifyFieldDisclosure(page, "#areaReader");
  assert.equal(await page.$eval("#areaStatus", node => getComputedStyle(node).display), "none");
  assert.doesNotMatch(await page.$eval("#areaDefinitionHeading", node => node.textContent), /lens/i);
  await page.goto(`${baseUrl}/semantic-areas/explorer/`);
  await page.waitForSelector("#graphSvg .empty-state");
  assert.deepEqual(await page.$$eval("#areasList .area-row", rows => rows.map(row => row.dataset.areaId)), areaIds);
  assert.equal(await page.$eval("#serverStatus", node => getComputedStyle(node).display), "none");
  assert.equal(await page.$("#graphSvg [role=button], #inspector button"), null);
  assert.equal(await page.$('input[type="search"], #searchResults, .search-shortcut'), null);
  const domain = '#areasList [data-area-id="area:domain"]';
  const checked = () => page.$$eval('#areasList input:checked', inputs => inputs.map(input => input.closest('.area-row').dataset.areaId));
  await page.click(`${domain} .area-title`);
  assert.deepEqual(await checked(), ['area:domain']);
  assert.equal(await page.$eval('#inspector h2', title => title.textContent), 'Domain');
  assert.ok(await page.$('.area-frame[data-area-frame-id="area:domain"]'));
  await page.click(domain, { offset: { x: 5, y: 5 } });
  assert.deepEqual(await checked(), []);
  assert.ok(await page.$('#graphSvg .empty-state'));
  assert.equal(await page.$('#areasList .area-row.selected, #inspector .inspector-header'), null);
  assert.match(await page.$eval('#graphStats', node => node.textContent), /^0 visible/);
  await page.click(`${domain} input`);
  const architectureCheck = '#areasList [data-area-id="area:architecture"] input';
  await page.keyboard.press('Tab');
  assert(await page.$eval(architectureCheck, input => input === document.activeElement));
  await page.keyboard.press('/');
  assert(await page.$eval(architectureCheck, input => input === document.activeElement));
  await page.keyboard.press("Space");
  assert(await page.$eval(architectureCheck, input => input.checked && input === document.activeElement));
  assert.deepEqual(await checked(), ['area:domain', 'area:architecture']);
  await page.click(`${domain} .area-meta`);
  assert.deepEqual(await checked(), ['area:architecture']);
  assert.equal(await page.$eval('#inspector h2', title => title.textContent), 'Architecture');
  await page.keyboard.press('Space');
  assert.deepEqual(await checked(), ['area:domain', 'area:architecture']);
  assert.equal(await page.$eval('#areaSelectionCount', node => node.textContent), `2/${areaIds.length}`);
  assert.equal(await page.$("#graphSvg .empty-state"), null);
  assert.equal(await page.$("#inspector [data-only-area], #inspector [data-activate-area]"), null);
  await page.$eval('.edge-hit[aria-label*="Architecture depends on area Semantic area Domain"]', edge => edge.focus());
  await page.keyboard.press("Enter");
  const dependencyDetails = await page.$eval("#inspector", node => node.innerText);
  assert.match(dependencyDetails, /The area requires release/);
  assert.match(dependencyDetails, /Linked definitions/i);
  assert.doesNotMatch(dependencyDetails, /relationship that topics or sections can have/);
  await page.goto(`${baseUrl}/semantic-areas/explorer/?area=area:architecture`);
  await page.waitForSelector('.node[data-node-id="architecture:architectural-participants:role-and-scope"]');
  await page.waitForFunction(() => document.title.includes(' · Design graph vocabulary · Design Explorer'));
  assert.equal(await page.title(), `${checkout} · Design graph vocabulary · Design Explorer`);
  assert.equal(await page.$eval('h1', node => node.textContent), 'Design graph vocabulary');
  assert.equal(await page.$eval('.app-header .design-explorer-link', node => node.textContent.trim()), 'Back to Design vocabulary');
  await verifyGraphPaneDividers(page, {
    left: 'explorerControls', right: 'explorerInspector', center: '.canvas-region', minCenter: 400, threeColumnWidth: 981,
  });
  assert.equal(await page.$$eval('.node[data-node-id="area:architecture"]', nodes => nodes.length), 0);
  // Dependency context may add frames from upstream areas.
  assert.equal(await page.$$eval('.facet-frame[data-facet-id^="architecture:"]', nodes => nodes.length), 3);
  assert.equal(await page.$('#predicatesList'), null);
  assert.ok(await page.$('#inspector details h4'));
  assert.ok(await page.$('#inspector details h5'));
  assert.equal(await page.$('#inspector details [data-select-node]'), null);
  const dependency = catalog.areas.find(area => area.id === 'area:architecture').definition.dependencies[0];
  assert.equal(await page.$eval(`#inspector [data-select-node="${dependency.target}"]`, button => button.textContent),
    `${dependency.target} ${dependency.accepts}`);
  assert.match(await page.$eval("#inspector", node => node.textContent), /Competency questions/);
  await page.$eval('.node[data-node-id="architecture:architectural-participants:role-and-scope"]', node => node.focus());
  await page.keyboard.press('Enter');
  await page.waitForFunction(() => document.querySelector("#inspector .definition-fields"));
  const inspector = await page.$eval("#inspector", node => node.textContent);
  assert.match(inspector, /Section type/);
  assert.match(inspector, /role/);
  assert.doesNotMatch(inspector, /knowledge-state|entry-points/);
  assert.equal(await page.$$eval("#inspector .definition-fields .source-card", nodes => nodes.length), 0);
  await verifyFieldDisclosure(page, "#inspector");
  assert.equal(await page.$$eval(".node.selected", nodes => nodes.length), 1);
  assert(await page.$eval('.node.selected rect', rect => {
    const style = getComputedStyle(rect);
    return style.stroke === 'rgb(23, 33, 43)' && parseFloat(style.strokeWidth) >= 4;
  }), 'Explorer selection uses the same strong outline as System Map selection');
  assert.ok(await page.$$eval(".node.muted", nodes => nodes.length) > 0);
  await page.click("#clearFocusButton");
  assert.equal(await page.$$eval(".node.selected", nodes => nodes.length), 0);
  await page.click("#allAreasButton");
  const graph = await page.evaluate(async () => {
    const response = await window.fixtureFetch('/api/semantic-model/graph');
    if (!response.ok) throw new Error(`Definition graph failed: ${response.status}`);
    return response.json();
  });
  assert.equal(await page.$$eval(".node", nodes => nodes.length), graph.stats.aspect_kind_count);
  assert.equal(await page.$$eval(".facet-frame", nodes => nodes.length), graph.stats.facet_kind_count);
  assert.deepEqual(await page.$$eval(".area-frame", nodes => nodes.map(node => node.dataset.areaFrameId).sort()),
    [...areaIds].sort());
  const frameColors = await page.$$eval('.area-frame', nodes => nodes.map(node => [
    node.dataset.areaFrameId, node.style.getPropertyValue('--frame-stroke'),
  ]));
  const sidebarColors = await page.$$eval('.area-row', nodes => nodes.map(node => [
    node.dataset.areaId, node.style.getPropertyValue('--area-stroke'),
  ]));
  assert.equal(new Set(frameColors.map(([, color]) => color)).size, areaIds.length);
  assert.deepEqual(frameColors.sort(), sidebarColors.sort());
  assert.deepEqual(frameColors.sort(), catalogColors.sort(), 'Cards and graphs use the same area colors');
  assert.deepEqual(await page.evaluate(() => {
    const style = getComputedStyle(document.body);
    return { font: style.fontFamily, ink: style.color };
  }), catalogTypography, 'Catalog and Explorer share interface typography');
  if (screenshot) await page.screenshot({ path: screenshot.replace(/\.png$/, '-all-areas.png') });
  await page.click('#collapseFacetsButton');
  assert.equal(await page.$$eval('.node', nodes => nodes.length), 0);
  assert.equal(await page.$$eval('.facet-frame', nodes => nodes.length), graph.stats.facet_kind_count);
  await page.click('#expandFacetsButton');
  assert.equal(await page.$$eval('.node', nodes => nodes.length), graph.stats.aspect_kind_count);
  await page.click("#fitButton");
  const beforeZoom = await page.$eval("#graphSvg", node => node.getAttribute("viewBox"));
  await page.mouse.move(780, 450);
  await page.mouse.wheel({ deltaY: -220 });
  await page.waitForFunction(before => document.querySelector("#graphSvg").getAttribute("viewBox") !== before, {}, beforeZoom);
  await page.click("#resetButton");
  assert.equal(await page.$$eval(".node", nodes => nodes.length), 0);
  // Collapsed relationships retain their original Aspect endpoints for inspection.
  await page.goto(`${baseUrl}/semantic-areas/explorer/?area=area:architecture`);
  await page.waitForSelector('[data-toggle-facet="architecture:system-context"]');
  await page.$eval('[data-toggle-facet="architecture:system-context"]', node => node.dispatchEvent(new MouseEvent('click', { bubbles: true })));
  assert.equal(await page.$$eval('.node[data-node-id="architecture:system-context:system-boundary-and-context"]', nodes => nodes.length), 0);
  assert.ok(await page.$$eval('.edge-path.derived', nodes => nodes.length) > 0);
  await page.$eval('.edge-path.derived + .edge-hit', node => node.dispatchEvent(new MouseEvent('click', { bubbles: true })));
  assert.match(await page.$eval('#inspector', node => node.textContent), /Derived connection/);
  await page.click('#inspector [data-expand-edge]');
  assert.equal(await page.$$eval('.node[data-node-id="architecture:system-context:system-boundary-and-context"]', nodes => nodes.length), 1);
  assert.match(await page.$eval('#inspector', node => node.textContent), /Relationship definition/);
  assert.match(await page.$eval('#inspector', node => node.textContent), /relationship that topics or sections can have/);
  await verifyPredicatePresentation(page, catalog.areas);
  await page.$eval('.area-frame[data-area-frame-id="area:architecture"]', node => node.dispatchEvent(new KeyboardEvent('keydown', { key: 'Enter', bubbles: true })));
  assert.match(await page.$eval('#inspector', node => node.textContent), /Competency questions/);
  // Restore a focused area and inspect captured source text after graph commands.
  await page.goto(`${baseUrl}/semantic-areas/explorer/?area=area:architecture&node=architecture:architectural-participants:role-and-scope`);
  await page.waitForFunction(() => document.querySelector("#inspector .definition-fields"));
  const unsafe = await page.evaluate(async () => {
    const { renderFields } = await import("/assets/semantic-model/definition_views.js");
    const host = document.createElement("div");
    host.innerHTML = renderFields([{ name: "test", label: '<img src=x onerror="window.injected=true">',
      type: "string", required: true, description: "<script>window.injected=true</script>", fields: [], columns: [] }]);
    const empty = document.createElement("div");
    empty.innerHTML = renderFields([]);
    if (empty.querySelector("button, details") || !empty.textContent.includes("No structured fields")) {
      throw new Error("An empty profile must explain its state without expansion controls");
    }
    return host.querySelector("img, script") !== null;
  });
  assert.equal(unsafe, false);
  if (screenshot) await page.screenshot({ path: screenshot });
  // Pointer movement preserves ownership, and empty container space still pans.
  const dragPoint = await page.$eval('.node[data-node-id="architecture:system-context:system-boundary-and-context"]', node => {
    const rect = node.getBoundingClientRect();
    return { x: rect.x + rect.width / 2, y: rect.y + rect.height / 2 };
  });
  await page.mouse.move(dragPoint.x, dragPoint.y);
  await page.mouse.down();
  await page.mouse.move(dragPoint.x + 600, dragPoint.y + 300, { steps: 8 });
  await page.mouse.up();
  assert.equal(await page.evaluate(async () => {
    const { state } = await import('/assets/semantic-model/state.js');
    const id = 'architecture:system-context:system-boundary-and-context';
    const owner = state.currentModel.aspectOwners.get(id);
    const point = state.positions.get(id);
    const frame = { ...state.positions.get(owner), ...state.nodeSizes.get(owner) };
    return point.x > frame.x && point.y > frame.y
      && point.x + 224 < frame.x + frame.width && point.y + 66 < frame.y + frame.height;
  }), true);
  const panPoint = await page.$eval('.facet-frame[data-facet-id="architecture:system-context"] > rect', node => {
    const rect = node.getBoundingClientRect();
    return { x: rect.x + rect.width / 2, y: rect.bottom - 4 };
  });
  const beforePan = await page.$eval('#graphSvg', node => node.getAttribute('viewBox'));
  await page.mouse.move(panPoint.x, panPoint.y);
  await page.mouse.down();
  await page.mouse.move(panPoint.x + 45, panPoint.y + 25, { steps: 5 });
  await page.mouse.up();
  assert.notEqual(await page.$eval('#graphSvg', node => node.getAttribute('viewBox')), beforePan);
  await verifyContainmentReview(page, baseUrl);
  assert.deepEqual(errors, []);
  // Following a neighbor in the inspector preserves the user's viewport.
  await page.goto(`${baseUrl}/semantic-areas/explorer/?area=area:architecture&node=architecture:architectural-participants`);
  const neighbor = '#inspector [data-select-node="architecture:architectural-participants:role-and-scope"]';
  await page.waitForSelector(neighbor);
  const before = await page.$eval("#graphSvg", node => node.getAttribute("viewBox"));
  await page.mouse.move(780, 450);
  await page.mouse.wheel({ deltaY: -220 });
  await page.waitForFunction(value => document.querySelector("#graphSvg").getAttribute("viewBox") !== value, {}, before);
  const zoomed = await page.$eval("#graphSvg", node => node.getAttribute("viewBox"));
  await page.click(neighbor);
  await page.waitForFunction(() => document.querySelector("#inspector .definition-fields"));
  assert.equal(await page.$eval("#graphSvg", node => node.getAttribute("viewBox")), zoomed);
  const fallback = await page.evaluate(async () => {
    const { renderInspector } = await import("/assets/semantic-model/inspector.js");
    const { renderDiagnostics } = await import("/assets/semantic-model/inspector_components.js");
    const { normalizeGraph } = await import("/assets/semantic-model/normalization.js");
    const { state, els } = await import("/assets/semantic-model/state.js");
    const diagnosticHtml = [
      { code: "corpus.model-definition-invalid", location: { path: "areas/model.md", span: { start: { line: 12 } } } },
      { id: "diagnostic-1", kind: "corpus.model-definition-invalid", source: { path: "areas/model.md", line: 12 } },
    ].map(diagnostic => renderDiagnostics([{ ...diagnostic, severity: "error", message: "<broken>" }]));
    const data = normalizeGraph({
      nodes: [
        { id: "orphan", kind: "aspect-kind", area_id: "area:unknown", details: { fields: [] } },
        { id: "context", kind: "context" },
        { id: "unresolved", kind: "unresolved" },
      ],
      edges: [{ id: "dangling", source_id: "orphan", target_id: "<missing>", predicate: "requires" }],
    });
    state.graph = data;
    state.indexes = { nodes: new Map(data.nodes.map(n => [n.id, n])),
      areas: new Map(data.areas.map(a => [a.id, a])), edges: new Map(data.edges.map(e => [e.id, e])) };
    const selections = [
      ...["orphan", "context", "unresolved"].map(id => ({ type: "node", id })),
      { type: "edge", id: "dangling" },
      ...["area", "edge", "node"].map(type => ({ type, id: "stale" })),
    ];
    const inspections = selections.map(selection => {
      state.selected = selection;
      renderInspector(data);
      return els.inspector.innerHTML;
    });
    return { diagnosticHtml, inspections };
  });
  for (const html of fallback.diagnosticHtml) {
    assert.match(html, /<strong>corpus.model-definition-invalid<\/strong>/);
    assert.match(html, /areas\/model.md:12/);
    assert.match(html, /&lt;broken&gt;/);
  }
  for (const html of fallback.inspections) assert.doesNotMatch(html, /undefined/);
  assert.match(fallback.inspections[3], /&lt;missing&gt;/);
  for (const html of fallback.inspections.slice(4)) assert.match(html, /Select a definition or relationship/);
  await verifyContainmentReview(page, baseUrl);
  await enter('.design-explorer-link');
  await page.waitForSelector('.area-card');
  await enter(openGraph);
  assert.equal(new URL(page.url()).pathname, '/semantic-areas/explorer/');
  await enter('[data-design-explorer-theme-link="semantic-areas"]');
  await page.waitForSelector('.area-card');
  assert.deepEqual(errors, []);
} catch (error) {
  console.error(JSON.stringify({ url: page?.url(), errors, failedRequests }));
  throw error;
} finally {
  await browser.close();
}
