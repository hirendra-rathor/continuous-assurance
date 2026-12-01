// Selected-connections browser regressions verify separately inspectable routes
// and rendering work during navigation, path selection, panel changes, and
// full-width connections. Focus and hover reveal the label of a displayed arrow.
// The arrow itself retains its selection emphasis.
// The parent scenario supplies the six-Perspective fixture; synthetic claims
// isolate presentation behavior without asserting new corpus relationships.
import assert from 'node:assert/strict';

export async function checkFocusRendering(page, screenshot) {
  await page.evaluate(async () => {
    const { createScene, ingest, expandToFacets } = await import('/assets/continuous-assurance/map/model.mjs');
    const { view } = window.mapReview;
    Object.assign(view.scene, createScene());
    ingest(view.scene, { ...view.payload, claims: [...view.payload.claims,
      ...[
        ['local-second', 'a/worker', 'a/other'], ['skip-state', 'a/worker', 's/record'],
        ['skip-check', 'a/peer', 'v/check'],
        ...Array.from({ length: 6 }, (_, i) => [`parallel-${i}`, 'a/worker', 'c/reader']),
      ].map(([id, source, target]) => ({ id, source, target, predicate: id })),
    ] });
    view.scene.nodes['a/other'].label = 'Workspace management and verification coordination across subsystems';
    view.scene.nodes['a/worker/aspect'].label = 'Connection details for workspace synchronization and verification';
    expandToFacets(view.scene); view.select('a/worker'); view.draw();
    view.scene.nodes['a/peer'].label = 'Application configuration retained for recovery';
    view.draw({ connections: false });
    view.scene.revealedPaths = [...view.reached.predecessors].map(([id, parents]) => [id, [...parents]]);
    view.draw({ overview: false }); view.setMode('focus'); view.connectionCanvas.fit();
  });
  const svg = '#selectedConnectionsCanvas';
  assert.equal(await page.$eval('#systemMapCanvas [data-facet-header="a/peer"] .node-title', node => node.textContent),
    'Application configuration retained for recovery', 'An overview facet uses the width released by its removed toggle');
  assert.deepEqual(await page.$$eval('.map-perspective-band', nodes => nodes.map(node => node.dataset.perspectiveId)), ['d', 'a', 'c', 'i', 's', 'v']);
  const context = () => page.evaluate(() => {
    const { scene } = window.mapReview.view;
    return { selected: scene.selected, root: scene.connectionRoot, paths: scene.revealedPaths };
  });
  const beforeBandClick = await context();
  const bandPoint = await page.$eval(svg, svg => {
    const bounds = svg.getBoundingClientRect();
    for (let y = bounds.top + 12; y < bounds.bottom - 12; y += 12) {
      for (let x = bounds.left + 12; x < bounds.right - 12; x += 12) {
        const hit = document.elementFromPoint(x, y);
        if (hit?.closest('.map-perspective-band') && !hit.closest('[role="button"]')) return { x, y };
      }
    }
    throw new Error('The fixture needs an exposed Perspective band');
  });
  await page.mouse.click(bandPoint.x, bandPoint.y);
  assert.deepEqual(await context(), beforeBandClick, 'A band click must not discard the root or revealed paths');
  // Each revealed arrow still has an independent pointer target.
  const arrows = await page.$$eval(svg + ' [data-map-edge-id]', nodes => nodes.map(node => node.dataset.mapEdgeId));
  for (const id of arrows) {
    const point = await page.$eval(svg, (svg, id) => {
      const group = [...svg.querySelectorAll('[data-map-edge-id]')].find(node => node.dataset.mapEdgeId === id);
      const path = group.querySelector('.edge-path'), transform = svg.getScreenCTM();
      for (let d = 12; d < path.getTotalLength() - 12; d += 8) {
        const point = path.getPointAtLength(d).matrixTransform(transform);
        if (document.elementFromPoint(point.x, point.y)?.closest('[data-map-edge-id]') === group) return { x: point.x, y: point.y };
      }
      return null;
    }, id);
    assert(point, `The connection ${id} must have its own pointer target`);
    await page.mouse.click(point.x, point.y);
    assert.equal(await page.evaluate(() => window.mapReview.view.scene.selected.id), id);
    assert(await page.$('.map-inspector .map-claim'));
  }
  await page.screenshot({ path: screenshot.replace('.png', '-review-focus.png'), fullPage: true });
  await checkInspectionLabels(page);

  await page.evaluate(() => {
    const { view } = window.mapReview;
    view.scene.hiddenPerspectives = [];
    view.setMode('split'); view.select('a/worker'); view.draw();
    const counts = { overview: 0, connections: 0 };
    const originals = [view.canvas.draw, view.connectionCanvas.draw];
    [view.canvas, view.connectionCanvas].forEach((canvas, i) => {
      canvas.draw = function (...args) { counts[i ? 'connections' : 'overview']++; return originals[i].apply(this, args); };
    });
    window.mapReview.renderWork = { counts, originals };
  });
  const reset = () => page.evaluate(() => Object.assign(window.mapReview.renderWork.counts, { overview: 0, connections: 0 }));
  const counts = () => page.evaluate(() => window.mapReview.renderWork.counts);
  await page.evaluate(() => window.mapReview.view.show('a/worker'));
  assert.deepEqual(await counts(), { overview: 0, connections: 1 }, 'Known-subject navigation reuses the visible overview');
  await reset();
  await page.evaluate(() => window.mapReview.view.select('a/worker', { inspectOnly: true }));
  assert.deepEqual(await counts(), { overview: 0, connections: 0 }, 'Inspection changes no rendered graph');
  await reset();
  await page.evaluate(() => window.mapReview.view.center('a/worker'));
  assert.deepEqual(await counts(), { overview: 0, connections: 0 }, 'Centering an already-visible subject only moves its camera');
  await page.evaluate(() => window.mapReview.view.center('a/worker/aspect'));
  assert.deepEqual(await counts(), { overview: 0, connections: 0 }, 'An Aspect link centers its already-visible facet');

  await reset();
  for (const panel of ['Graph controls', 'Inspector']) {
    await page.click(`[data-map-focus="${panel}"]`);
    await page.click(`[data-map-focus="${panel}"]`);
  }
  assert.deepEqual(await counts(), { overview: 0, connections: 0 }, 'Panel visibility changes must preserve the rendered graphs');
  await page.evaluate(() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve))));
  const camera = await page.evaluate(() => ({ ...window.mapReview.view.scene.viewBox }));
  await page.focus('.map-canvas-divider'); await page.keyboard.press('Home');
  await page.evaluate(() => {
    const { view } = window.mapReview;
    view.select('d/intent'); view.toggle('s'); view.scene.hiddenPerspectives = ['i']; view.draw();
  });
  assert.deepEqual(await counts(), { overview: 0, connections: 2 }, 'Focus-only changes defer the overview and its disclosure does not redraw connections');
  await page.focus('.map-canvas-divider'); await page.keyboard.press('Enter');
  assert.deepEqual(await counts(), { overview: 1, connections: 2 }, 'Returning to split mode draws only the stale overview');
  assert(await page.$('#systemMapCanvas .map-facet.selected[data-facet-id="d/intent"]'));
  assert.equal(await page.$('#systemMapCanvas [data-facet-header="i/api"]'), null);
  await page.waitForFunction(camera => ['x', 'y', 'width', 'height'].every(key =>
    Math.abs(window.mapReview.view.scene.viewBox[key] - camera[key]) < .001), {}, camera);

  await page.evaluate(() => {
    const { view } = window.mapReview;
    view.select('a/worker', { inspectOnly: true, viewport: 'connections' });
    const edge = view.connectionCanvas.edges.find(edge => view.scene.nodes[edge.source].node_kind === 'facet'
      && edge.claims.some(claim => claim.source !== edge.source));
    if (!edge) throw new Error('Fixture must provide a summary whose source projects an Aspect to a Facet.');
    view.inspectEdge(edge); view.setMode('focus');
  });
  assert(await page.$('.map-inspector .map-claim'));
  await page.evaluate(() => {
    const { view, renderWork } = window.mapReview;
    [view.canvas.draw, view.connectionCanvas.draw] = renderWork.originals;
  });
  assert(await page.evaluate(async () => {
    const { view } = window.mapReview;
    view.setMode('split');
    const fetchPage = view.services.fetchPage;
    const id = 'a/looked-up';
    view.services.fetchPage = async () => ({ ...view.payload, focus_id: id,
      nodes: [{ ...view.scene.nodes['a/worker'], id, label: 'Looked-up participant' }] });
    try { await view.show(id); }
    finally { view.services.fetchPage = fetchPage; }
    const box = view.canvas.layout.boxes.get(id), viewport = view.scene.viewBox;
    return view.scene.selected.id === id && box
      && box.x + box.width / 2 > viewport.x && box.x + box.width / 2 < viewport.x + viewport.width
      && box.y > viewport.y && box.y + box.height < viewport.y + viewport.height;
  }), 'A subject discovered beneath an expanded kind must appear and be centered before navigation completes');
}

async function checkInspectionLabels(page) {
  const svg = '#selectedConnectionsCanvas';
  const edge = svg + ' [data-map-edge][aria-label*="parallel-0"]';
  const paths = await page.evaluate(() => window.mapReview.view.scene.revealedPaths);
  await page.$eval(edge, node => node.focus());
  assert(await page.$(svg + ' .edge-label[visibility="visible"]'));
  await page.keyboard.press('Enter');
  assert(await page.$('.map-inspector .map-claim'));
  await page.click('.map-claim [data-map-focus="target"]');
  assert.equal(await page.evaluate(() => window.mapReview.view.scene.selected.id), 'c/reader');
  assert.equal(await page.evaluate(() => window.mapReview.view.scene.connectionRoot), 'a/worker');
  assert.deepEqual(await page.evaluate(() => window.mapReview.view.scene.revealedPaths), paths);
  await page.$eval(svg, node => node.focus());
  await page.mouse.move(0, 0);
  const root = svg + ' .map-facet.connection-root';
  assert.equal(await page.$eval(root, node => node.dataset.facetId), 'a/worker');
  assert.notEqual(await page.$eval(root + ' > rect', node => getComputedStyle(node).strokeDasharray), 'none');
}
