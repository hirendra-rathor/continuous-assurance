// Browser regressions for Graphs tab recovery and reading navigation.
// Real catalog and Mermaid payloads exercise the shared canvas; intercepted
// responses isolate acquisition failures, invalid payloads, and article links.
import { fixtureResponse } from "./browser_session.mjs";
import assert from "node:assert/strict";

const areaPath = '/semantic-areas/area:domain/';
const apiPath = '/api/design-explorer/semantic-areas/';
const graphQuery = '?view=graphs&graph=..%2Fartifact-topology';
const respond = (request, body, status=200) => request.respond({status,contentType:'application/json',body:JSON.stringify(body)});
const ready = page => page.waitForFunction(() => !document.querySelector('#areaGraphView').hidden
  && !document.querySelector('#areaGraphCanvas').hidden && !document.querySelector('.area-graphs-retry'));

async function intercept(page, handler, run) {
  await page.setRequestInterception(true);
  const listener = request => { if (!handler(request, new URL(request.url()))) request.continue(); };
  page.on('request', listener);
  try { await run(); }
  finally { page.off('request', listener); await page.setRequestInterception(false); }
}

export async function verifyGraphRecoveryAndReading(page, baseUrl) {
  const catalog = (await fixtureResponse(page, `${baseUrl}${apiPath}graphs?area_id=area:domain`)).body;
  const payload = (await fixtureResponse(page, `${baseUrl}${apiPath}graph?area_id=area:domain&graph_id=..%2Fartifact-topology`)).body;
  const href = `${baseUrl}${areaPath}${graphQuery}`;

  // Both empty and partially usable diagnostic catalogs recover without reload.
  for (const partial of [false, true]) {
    let reads = 0;
    const failed = structuredClone(catalog);
    const diagnostic = {code:'design-explorer.graph-catalog-unavailable',message:'Catalog temporarily unavailable'};
    if (partial) failed.graphs[0].diagnostics.push(diagnostic);
    else { failed.graphs = []; failed.diagnostics.push(diagnostic); }
    await intercept(page, (request,url) => url.pathname === `${apiPath}graphs`
      ? respond(request, ++reads === 1 ? failed : catalog) : null, async () => {
      await page.goto(href);
      await page.waitForSelector('.area-graphs-retry');
      assert.match(await page.$eval('#areaGraphsStatus',n=>n.textContent), /Catalog temporarily unavailable/);
      await page.click('.area-graphs-retry');
      await ready(page);
      assert.equal(reads, 2);
      assert.equal(page.url(), href);
    });
  }

  // Failed mounts, including failures after node decoration, must evict payloads.
  for (const partialMount of [false, true]) {
    let reads = 0;
    const failed = structuredClone(payload);
    if (partialMount) failed.diagram.graph.edges[0].dom_ids = ['missing-edge'];
    else failed.diagram.root_id = 'missing-root';
    await intercept(page, (request,url) => url.pathname === `${apiPath}graph`
      ? respond(request, ++reads === 1 ? failed : payload) : null, async () => {
      await page.goto(href);
      await page.waitForSelector('.area-graphs-retry');
      assert.match(await page.$eval('#areaGraphsStatus',n=>n.textContent), partialMount ? /Rendered edge is unavailable/ : /root identity/);
      assert.equal(await page.$eval('#areaGraphCanvas',n=>n.hidden), true);
      assert.equal(await page.$eval('#areaGraphFit',n=>n.disabled), true);
      assert.equal(await page.$eval('#areaGraphSource',n=>n.textContent), payload.source);
      await page.click('.area-graphs-retry');
      await ready(page);
      assert.equal(reads, 2, 'Retry must acquire a new graph payload after a mount failure');
      await page.$eval('#areaGraphCanvas [data-node-id="model"]',n=>n.dispatchEvent(new MouseEvent('click',{bubbles:true})));
      await page.waitForSelector('#areaGraphSelection');
      assert.match(await page.$eval('#areaGraphSelection', n => n.textContent), /Model/);
    });
  }

  // A failed fetch cannot present the old graph under a new current navigation link.
  let reject = true;
  await page.goto(href);
  await ready(page);
  await intercept(page, (request,url) => reject && url.pathname === `${apiPath}graph`
    && url.searchParams.get('graph_id') === 'facet-traceability'
    ? respond(request, {error:'Graph request unavailable'}, 503) : null, async () => {
    await page.click('#areaGraphsList [data-graph-id="facet-traceability"]');
    await page.waitForSelector('.area-graphs-retry');
    assert.equal(await page.$eval('#areaGraphView',n=>n.hidden), true);
    assert.equal(await page.$eval('#areaGraphCopy',n=>n.disabled), true);
    assert.equal(await page.$eval('#areaGraphsList [aria-current="page"]',n=>n.dataset.graphId), 'facet-traceability');
    reject = false;
    await page.click('.area-graphs-retry');
    await ready(page);
    assert.equal(await page.$eval('#areaGraphTitle',n=>n.textContent), 'Facet traceability');
  });

  await verifyReadingNavigation(page, href, payload, catalog);
}

async function verifyReadingNavigation(page, href, payload, catalog) {
  const articleHref = `${areaPath}${graphQuery}&document=review.md`;
  const fixture = structuredClone(payload);
  fixture.node_links = [{node_id:'model',label:'Read explanation',href:articleHref}];
  const inventory = structuredClone(catalog);
  inventory.diagnostics.push({code:'design-explorer.graph-index-unavailable',message:'Index unavailable'});
  const article = {label:'Review explanation',diagnostics:[],anchors:{section:'line-20'},html:
    `<h1 id="line-1">Review explanation</h1><p><a href="${articleHref}#section">Jump to section</a></p>`
    + '<p>Context for the reader.</p>'.repeat(30)
    + '<h2 id="line-20">Section</h2><p><a>Unavailable link</a></p>'
    + '<p>Further reading context.</p>'.repeat(30)};
  let reads = 0, catalogReads = 0;
  await intercept(page, (request,url) => {
    if (url.pathname === `${apiPath}graphs`) { catalogReads++; return respond(request,inventory); }
    if (url.pathname === `${apiPath}graph`) return respond(request,fixture);
    if (url.pathname === `${apiPath}explanation`) { reads++; return respond(request,article); }
    return null;
  }, async () => {
    await page.goto(href);
    await page.waitForFunction(()=>!document.querySelector('#areaGraphView').hidden
      && !document.querySelector('#areaGraphCanvas').hidden);
    const history = await page.evaluate(()=>window.history.length);
    await page.evaluate(() => {
      for (let i=0;i<3;i++) {
        document.querySelector('#areaGraphsTab').click();
        document.querySelector('#areaGraphsList [aria-current="page"]').click();
      }
    });
    assert.equal(await page.evaluate(()=>window.history.length), history);
    await page.$eval('#areaGraphCanvas [data-node-id="model"]',n=>n.dispatchEvent(new MouseEvent('click',{bubbles:true})));
    await page.waitForSelector('#areaGraphSelection a');
    await page.click('#areaGraphSelection a');
    await page.waitForSelector('#areaGraphArticle h1');
    const initialCatalogReads = catalogReads;
    assert.ok(await page.$eval('#areaGraphDocument',n=>Math.abs(n.getBoundingClientRect().top-96)<2), 'A new article starts at the reading panel');
    await page.$eval('#areaGraphArticle h1',n=>{n.dataset.retained='yes';});
    await page.click('#areaGraphArticle a[href]');
    await page.waitForFunction(()=>Math.abs(document.querySelector('#line-20').getBoundingClientRect().top-96)<2);
    assert.equal(reads, 1, 'Fragment navigation reuses the displayed article');
    assert.equal(catalogReads, initialCatalogReads, 'Fragment navigation also skips diagnostic catalog acquisition');
    assert.equal(await page.$eval('#areaGraphArticle h1',n=>n.dataset.retained), 'yes');
    const fragmentHistory = await page.evaluate(()=>window.history.length);
    await page.$eval('#areaGraphArticle a[href]',n=>n.click());
    assert.equal(await page.evaluate(()=>window.history.length), fragmentHistory);
    await page.$eval('#areaGraphArticle a:not([href])',n=>n.click());
    // SVG anchors are handled by the canvas, not the article navigation handler.
    await page.evaluate(() => {
      const svg=document.createElementNS('http://www.w3.org/2000/svg','svg');
      const link=document.createElementNS('http://www.w3.org/2000/svg','a');
      link.setAttribute('href','#section');
      link.addEventListener('click',event=>event.preventDefault());
      svg.append(link); document.querySelector('#areaGraphArticle').append(svg);
      link.dispatchEvent(new MouseEvent('click',{bubbles:true,cancelable:true}));
      svg.remove();
    });
    assert.equal(reads, 1);
    await page.click('#areaGraphReturn');
    await page.waitForFunction(()=>!document.querySelector('#areaGraphView').hidden
      && !document.querySelector('#areaGraphCanvas').hidden);
    assert.ok(await page.$eval('#areaGraphView',n=>Math.abs(n.getBoundingClientRect().top-96)<2), 'Returning to a graph starts at its heading');
    await page.goBack();
    await page.waitForFunction(()=>!document.querySelector('#areaGraphDocument').hidden);
    assert.equal(reads, 1);
    assert.equal(await page.$eval('#areaGraphArticle h1',n=>n.dataset.retained), 'yes');
  });
}
