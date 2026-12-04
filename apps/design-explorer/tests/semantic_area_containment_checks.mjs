// Focused browser checks for containment controls, selection, and collapsed summaries.
// The semantic-area smoke suite supplies its page; synthetic endpoints exercise rare supported cases.
import assert from 'node:assert/strict';

export async function verifyContainmentReview(page, baseUrl) {
  await page.goto(`${baseUrl}/semantic-areas/explorer/?area=area:architecture`);
  await page.waitForSelector('.facet-frame');
  await page.click('#allAreasButton');
  const inventory = await page.$eval('#graphStats', e => e.textContent.split(' · ')[0]);
  await page.click('#collapseFacetsButton');
  assert.equal(await page.$eval('#graphStats', e => e.textContent.split(' · ')[0]), inventory);
  assert.equal(await page.$eval('[data-area-frame-id="area:architecture"] .frame-count', e => e.textContent), '7 definitions');
  const toggleSelector = '[data-toggle-facet="architecture:system-context"]';
  const toggle = await page.$(toggleSelector);
  const box = await toggle.boundingBox();
  const hit = await page.evaluate(({x,y}) => document.elementFromPoint(x,y)?.closest('[data-toggle-facet]')?.dataset.toggleFacet,
    {x:box.x + box.width/2,y:box.y + box.height/2});
  assert.equal(hit, 'architecture:system-context');
  await page.mouse.click(box.x + box.width/2, box.y + box.height/2);
  assert.equal(await page.$eval(toggleSelector, e => e.getAttribute('aria-expanded')), 'true');
  await page.click('#collapseFacetsButton');
  const hostEdge = '[data-edge-label-id*="architecture:hosts-participant"]';
  assert.equal(await page.$eval(hostEdge, edge => edge.textContent), 'hosts · 1 derived');
  await page.$eval(hostEdge, edge => edge.dispatchEvent(new MouseEvent('click', { bubbles: true })));
  assert.equal(await page.$eval('#selectedButton', e => e.disabled), false);
  await page.click('#selectedButton');
  assert.match(await page.$eval('#inspector', e => e.textContent), /Derived connection/);
  await page.click('#clearFocusButton');
  assert.equal(await page.$eval('#clearFocusButton', e => e.disabled), true);
  assert.match(await page.$eval('#inspector', e => e.textContent), /Select a definition or relationship/);
  await page.click('#allAreasButton');
  await page.click('#expandFacetsButton');
  await page.$eval('[data-node-id="verification:tests:verification-approach"]', e => e.dispatchEvent(new MouseEvent('click', {bubbles:true})));
  // Intended test targets span four Perspectives and exclude both State Aspects.
  assert.equal(await page.$$eval('.edge-path.highlighted', e => e.length), 13);
  assert.ok(await page.$$eval('.facet-frame.muted', e => e.length) > 0);
  assert.ok(await page.$$eval('.facet-controls.muted', e => e.length) > 0);

  // Keep the real catalog and add only an internal Aspect relationship and an unresolved endpoint.
  const graph = await page.evaluate(async () => (await window.fixtureFetch('/api/semantic-model/graph')).json());
  const facet = graph.nodes.find(n => n.id === 'state-management:state-elements');
  const [first, second] = facet.details.aspects;
  const longLabel = 'a-predicate-name-long-enough-to-require-truncation';
  graph.nodes.push({id:'review:missing',kind:'unresolved',label:'Missing endpoint',area_id:''});
  for (const [id, target] of [['review:internal', second.id], ['review:internal-other', second.id], ['review:external', 'review:missing']]) {
    graph.edges.push({id,area_id:'area:state-management',predicate:id,predicate_label:longLabel,
      source_id:first.id,target_id:target,category:'predicate-definition'});
    graph.predicates.push({id,label:longLabel,direction:'directed'});
  }
  await page.setRequestInterception(true);
  const intercept = request => new URL(request.url()).pathname === '/api/semantic-model/graph'
    ? request.respond({status:200,contentType:'application/json',body:JSON.stringify(graph)}) : request.continue();
  page.on('request', intercept);
  try {
    await page.goto(`${baseUrl}/semantic-areas/explorer/?area=area:state-management`);
    await page.waitForSelector('[data-node-id="review:missing"]');
    const externalSelector = '[data-area-frame-id="__external_unresolved_context__"]';
    assert.equal(await page.$eval(externalSelector, e => e.getAttribute('role')), null);
    assert.equal(await page.$eval(externalSelector, e => e.getAttribute('tabindex')), null);
    await page.$eval(externalSelector, e => e.dispatchEvent(new MouseEvent('click', {bubbles:true})));
    assert.match(await page.$eval('#inspector', e => e.textContent), /Semantic area/);
    const endpoint = await page.$('[data-node-id="review:missing"]');
    const endpointBox = await endpoint.boundingBox();
    await page.mouse.move(endpointBox.x + 10, endpointBox.y + 10);
    await page.mouse.down();
    await page.mouse.move(endpointBox.x + 100, endpointBox.y + 100, {steps:5});
    await page.mouse.up();
    const drag = await page.evaluate(async () => {
      const {state} = await import('/assets/semantic-model/state.js');
      const {renderGraph} = await import('/assets/semantic-model/graph_render.js');
      const before = state.positions.get('review:missing');
      const frame = state.regionSlots.get(state.currentModel.nodeRegions.get('review:missing'));
      const saved = state.manualPositions.get('review:missing');
      renderGraph(state.currentModel, {relayout:true});
      return {before, after:state.positions.get('review:missing'), saved,
        inside:before.x>=frame.x && before.x+224<=frame.x+frame.width
          && before.y>=frame.y && before.y+66<=frame.y+frame.height};
    });
    assert.ok(drag.saved);
    assert.equal(drag.inside, true);
    assert.deepEqual(drag.after, drag.before);
    await page.click('#collapseFacetsButton');
    const internal = await page.evaluate(() => {
      const label = [...document.querySelectorAll('[data-edge-label-id]')].find(e => e.dataset.edgeLabelId.includes('review:internal'));
      const facet = document.querySelector('[data-facet-id="state-management:state-elements"]');
      const l=label.getBoundingClientRect(), f=facet.getBoundingClientRect();
      const other = [...document.querySelectorAll('[data-edge-label-id]')].find(e=>e.dataset.edgeLabelId.includes('review:internal-other')).getBoundingClientRect();
      return {separate:other.top>l.bottom && other.bottom<f.bottom,text:label.textContent,inside:l.left>=f.left && l.right<=f.right && l.top>f.top && l.bottom<f.bottom,
        path: [...document.querySelectorAll('[data-edge-id]')].some(e=>e.dataset.edgeId.includes('review:internal'))};
    });
    assert.equal(internal.inside, true);
    assert.equal(internal.separate, true);
    assert.equal(internal.path, false);
    assert.match(internal.text, / · 1 derived$/);
    await page.$$eval('[data-edge-label-id]', labels => labels.find(e => e.dataset.edgeLabelId.includes('review:internal')).dispatchEvent(new MouseEvent('click', {bubbles:true})));
    assert.match(await page.$eval('#inspector', e => e.textContent), /Derived connection/);
    await page.click('[data-expand-edge="review:internal"]');
    assert.ok(await page.$(`[data-node-id="${first.id}"]`));
    assert.ok(await page.$(`[data-node-id="${second.id}"]`));
  } finally {
    page.off('request', intercept);
    await page.setRequestInterception(false);
  }
}
