// Browser assertions for the area Graphs tab using real maintained Mermaid views.
// The shared Design Explorer scenario supplies the server and browser; failures below
// replace only graph transport to exercise retry and independent navigation.
import assert from "node:assert/strict";

export async function verifyExplanationGraphs(page, baseUrl) {
  await page.goto(`${baseUrl}/semantic-areas/area:domain/`);
  await page.waitForSelector(".definition-field-structure");
  // Merely visiting another tab must not turn the default facet into a deep link.
  await page.click('#areaGraphsTab');
  await page.waitForSelector('#areaGraphCanvas svg .node', {timeout:90000});
  await page.click('#areaModelTab');
  assert.equal(new URL(page.url()).searchParams.has('facet'), false);
  await page.reload();
  await page.waitForSelector('.area-reader-article');
  assert.equal(await page.evaluate(() => window.scrollY), 0);
  const secondFacet = await page.$eval('.area-reader-sidebar > nav > ul > li:nth-child(2) > a', node => node.dataset.facetId);
  await page.click('.area-reader-sidebar > nav > ul > li:nth-child(2) > a');
  await page.waitForFunction(id => document.querySelector('.area-reader-article')?.dataset.facetId === id, {}, secondFacet);
  assert.equal(await page.$$eval('#areaDefinition a[href*="view=graphs"]', nodes=>nodes.length), 0);
  const definitionScroll = await page.evaluate(() => {
    const field = document.querySelector('.area-reader-fields');
    field.open = true;
    window.scrollTo(0, 200);
    return window.scrollY;
  });
  await page.click("#areaGraphsTab");
  await page.waitForSelector('#areaGraphCanvas svg .node', {timeout:90000});
  assert.deepEqual(await page.$$eval('#areaGraphsList a', nodes=>nodes.slice(0,4).map(n=>n.textContent)), ['Artifact topology','Shared Facet traceability','Facet traceability','Aspect traceability']);
  assert.equal(await page.$$eval('#areaGraphsList a', nodes=>nodes.length), 10);
  for (const kind of ['intentions', 'domain-concepts']) {
    assert.ok(await page.$(`#areaGraphsList [data-graph-id="${kind}"]`));
  }
  assert.match(await page.$eval('#areaGraphTitle', n=>n.textContent), /Artifact topology/);
  // Tab switching retains the existing definition DOM and its reading position.
  await page.evaluate(() => document.querySelector('#areaModelTab').click());
  await page.waitForFunction(scroll => window.scrollY === scroll, {}, definitionScroll);
  assert.equal(await page.$eval('.area-reader-fields', node=>node.open), true);
  assert.equal(await page.$eval('.area-reader-article', node=>node.dataset.facetId), secondFacet);
  await page.evaluate(() => document.querySelector('#areaGraphsTab').click());
  await page.waitForFunction(() => !document.querySelector('#areaGraphsPanel').hidden);
  await page.click('#areaGraphsList [data-graph-id="facet-traceability"]');
  await page.waitForSelector('#areaGraphCanvas [data-node-id="n6"]', {timeout:90000});
  await page.$eval('#areaGraphCanvas [data-node-id="n6"]', n=>n.dispatchEvent(new MouseEvent('click',{bubbles:true})));
  await page.waitForSelector('#areaGraphSelection a');
  const model = await page.$('#areaGraphCanvas [data-node-id="n6"]');
  const nodeBox = await model.boundingBox();
  const initialPosition = await model.evaluate(n=>n.getAttribute('transform'));
  await page.mouse.move(nodeBox.x+nodeBox.width/2,nodeBox.y+nodeBox.height/2);
  await page.mouse.down();
  await page.mouse.move(nodeBox.x+nodeBox.width/2+25,nodeBox.y+nodeBox.height/2+20,{steps:4});
  await page.mouse.up();
  const movedPosition = await model.evaluate(n=>n.getAttribute('transform'));
  assert.notEqual(movedPosition,initialPosition);
  const canvas = await page.$('#areaGraphCanvas svg');
  const bounds = await canvas.boundingBox();
  await page.mouse.move(bounds.x+bounds.width/2,bounds.y+bounds.height/2);
  await page.mouse.wheel({deltaY:-150});
  const viewBox = await canvas.evaluate(n=>n.getAttribute('viewBox'));
  await page.click('#areaGraphSelection a');
  await page.waitForSelector('#areaGraphArticle h1');
  assert.match(page.url(), /document=semantic-model.md/);
  const articleLocation = page.url();
  await page.evaluate(() => document.querySelector('#areaModelTab').click());
  await page.evaluate(() => document.querySelector('#areaGraphsTab').click());
  await page.waitForSelector('#areaGraphArticle h1', {visible:true});
  assert.equal(page.url(), articleLocation);
  await page.click('#areaGraphReturn');
  await page.waitForFunction(()=>!document.querySelector('#areaGraphView').hidden);
  assert.equal(await canvas.evaluate(n=>n.getAttribute('viewBox')),viewBox);
  assert.equal(await model.evaluate(n=>n.getAttribute('transform')),movedPosition);
  assert.match(await page.$eval('#areaGraphSelection',n=>n.textContent),/purpose and scope/i);
  await page.goBack();
  await page.waitForSelector('#areaGraphArticle h1');
  await page.goForward();
  await page.waitForFunction(()=>!document.querySelector('#areaGraphView').hidden);
  assert.equal(await canvas.evaluate(n=>n.getAttribute('viewBox')),viewBox);
  await page.evaluate(()=>Object.defineProperty(navigator,'clipboard',{configurable:true,value:{writeText:async value=>{window.copiedGraphLink=value;}}}));
  await page.click('#areaGraphCopy');
  assert.match(await page.evaluate(()=>window.copiedGraphLink),/view=graphs&graph=facet-traceability$/);

  await page.click('#areaGraphsList [data-graph-id="facet-traceability"]');
  await page.waitForSelector('#areaGraphCanvas [data-node-id="n6"]',{timeout:90000});
  const traceabilityLocation = page.url();
  await page.evaluate(() => document.querySelector('#areaModelTab').click());
  await page.click('.area-reader-sidebar [data-facet-id]');
  await page.evaluate(() => document.querySelector('#areaGraphsTab').click());
  await page.waitForSelector('#areaGraphCanvas [data-node-id="n6"]', {visible:true});
  assert.equal(page.url(), traceabilityLocation);
  assert.equal(await page.$eval('#areaGraphTitle', node => node.textContent), 'Facet traceability');
  await page.click('#areaGraphEnlarge');
  assert.equal(await page.$eval('#areaGraphEnlarge',n=>n.getAttribute('aria-pressed')),'true');
  await page.click('#areaGraphEnlarge');
  for (const width of [1500,390]) {
    await page.setViewport({width,height:1000});
    assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth>window.innerWidth),false);
  }
  await page.setViewport({width:1600,height:1000});

  // Returning to a loaded graph while another request is pending keeps its canvas.
  await page.setRequestInterception(true);
  let held;
  let release;
  const captured = new Promise(resolve=>{release=resolve;});
  const hold = request => {
    const url = new URL(request.url());
    if (url.pathname === '/api/design-explorer/semantic-areas/graph' && url.searchParams.get('graph_id')==='domain-participants') {
      held=request; release();
    } else request.continue();
  };
  page.on('request',hold);
  try {
    await page.click('#areaGraphsList [data-graph-id="domain-participants"]');
    await captured;
    await page.click('#areaGraphsList [data-graph-id="facet-traceability"]');
    assert.equal(await page.$eval('#areaGraphCanvas',n=>n.hidden),false);
    const late = page.waitForResponse(r=>r.url().includes('graph_id=domain-participants'));
    await held.continue();
    await (await late).json();
    assert.equal(await page.$eval('#areaGraphTitle',n=>n.textContent),'Facet traceability');
  } finally {
    if (held && !held.isInterceptResolutionHandled()) await held.continue();
    page.off('request',hold); await page.setRequestInterception(false);
  }

  await page.setRequestInterception(true);
  let reject = true;
  const intercept = request => {
    const url = new URL(request.url());
    if (reject && url.pathname === '/api/design-explorer/semantic-areas/graph' && url.searchParams.get('graph_id')==='domain-concepts') {
      request.respond({status:200,contentType:'application/json',body:JSON.stringify({
        id:'domain-concepts',diagram:null,source:'flowchart LR\n A --> B',basis:[],node_links:[],
        diagnostics:[{code:'design-explorer.graph-unavailable',message:'Renderer temporarily unavailable'}],
        href:'/semantic-areas/area:domain/?view=graphs&graph=domain-concepts',
      })});
    } else request.continue();
  };
  page.on('request',intercept);
  try {
    await page.click('#areaGraphsList [data-graph-id="domain-concepts"]');
    await page.waitForSelector('.area-graphs-retry');
    assert.match(await page.$eval('#areaGraphsStatus',n=>n.textContent),/Renderer temporarily unavailable/);
    assert.match(await page.$eval('#areaGraphSource',n=>n.textContent),/A --> B/);
    reject=false;
    await page.click('.area-graphs-retry');
    await page.waitForSelector('#areaGraphCanvas [data-node-id="n0"]',{timeout:90000});
  } finally { page.off('request',intercept); await page.setRequestInterception(false); }
  const href=page.url();
  await page.reload();
  await page.waitForSelector('#areaGraphCanvas [data-node-id="n0"]',{timeout:90000});
  assert.equal(page.url(),href);
  await page.click('#areaModelTab');
  assert.equal(await page.$eval('#areaModelPanel',n=>n.hidden),false);
  assert.equal(await page.$$eval('#areaDefinition a[href*="view=graphs"]', nodes=>nodes.length),0);

  // The shared map opens the owning area's Facet view, whose neighboring Aspect
  // link then opens that definition under its own Perspective.
  await page.goto(`${baseUrl}/semantic-areas/area:domain/?view=graphs&graph=..%2Ffacet-traceability`);
  await page.waitForSelector('#areaGraphCanvas [data-node-id="f7"]', {timeout:90000});
  await page.$eval('#areaGraphCanvas [data-node-id="f7"]', n=>n.dispatchEvent(new MouseEvent('click',{bubbles:true})));
  await page.waitForSelector('#areaGraphSelection a');
  await page.click('#areaGraphSelection a');
  await page.waitForSelector('#areaGraphArticle h1');
  assert.equal(new URL(page.url()).pathname, '/semantic-areas/area:architecture/');
  assert.equal(new URL(page.url()).searchParams.get('document'), 'semantic-model.md');
  assert.equal(new URL(page.url()).hash, '#architectural-participants');
  await page.goto(`${baseUrl}/semantic-areas/area:architecture/?view=graphs&graph=architectural-participants`);
  await page.waitForSelector('#areaGraphCanvas [data-node-id="n6"]', {timeout:90000});
  await page.$eval('#areaGraphCanvas [data-node-id="n6"]', n=>n.dispatchEvent(new MouseEvent('click',{bubbles:true})));
  await page.waitForSelector('#areaGraphSelection a');
  await page.click('#areaGraphSelection a');
  await page.waitForSelector('#areaGraphArticle h1');
  assert.equal(new URL(page.url()).pathname, '/semantic-areas/area:state-management/');
  assert.equal(new URL(page.url()).searchParams.get('document'), 'semantic-model.md');
  assert.equal(new URL(page.url()).hash, '#state-elements');
}
