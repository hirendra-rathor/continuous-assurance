// Browser regressions use the captured overview for map entry, then deterministic
// graph replies for controls, availability reasons, concurrent requests, and
// inspector article section boundaries; the latter uses sanitized HTML fixtures.
import assert from 'node:assert/strict';

export async function checkMapReview(page, screenshot) {
  const articles = await page.evaluate(async () => {
    const { facetArticle } = await import('/assets/continuous-assurance/views/inline-facet.mjs');
    const { articleContent } = await import('/assets/continuous-assurance/views/article.mjs');
    const facet = { id: 'article', label: 'Article', href: '/continuous-assurance/facet/?snapshot_id=sections&facet_id=article' };
    const html = '<h1 id="line-1">Article</h1><h2 id="line-3">Role</h2>'
      + '<p>Retained role.</p><h3 id="line-5">Relationships</h3><table><tr><td>Ordinary content</td></tr></table>'
      + '<h2 id="line-8"> ReLaTiOnShIpS </h2><table><tr><td>Hidden claim</td></tr></table>'
      + '<h2 id="line-11">Qualifications</h2><p>Retained qualification.</p>'
      + '<h2>Relationships</h2><p>Unanchored authored HTML.</p>';
    const payload = { kind: 'continuous-assurance-reading', view: 'facet', snapshot_id: 'sections',
      id: facet.id, label: facet.label, complete: true, article: { html } };
    const services = { fetchPage: async () => payload };
    const inspector = facetArticle(facet, { services, titleLevel: 2 });
    const inline = facetArticle(facet, { services, titleLevel: 3 });
    await inspector.load(); await inline.load();
    const { content: standalone } = articleContent(payload);
    return { inspector: inspector.body.textContent,
      tables: [...inspector.body.querySelectorAll('table')].map(table => table.textContent),
      inline: inline.body.textContent, standalone: standalone.textContent, original: payload.article.html };
  });
  assert.doesNotMatch(articles.inspector, /Hidden claim|ReLaTiOnShIpS/);
  assert.match(articles.inspector, /Retained role\.RelationshipsOrdinary contentShow relationships in the design graphQualificationsRetained qualification\./);
  assert.match(articles.inspector, /Unanchored authored HTML\./);
  assert.deepEqual(articles.tables, ['Ordinary content']);
  for (const content of [articles.inline, articles.standalone]) {
    assert.doesNotMatch(content, /Hidden claim|ReLaTiOnShIpS/);
    assert.match(content, /RelationshipsOrdinary content/);
    assert.match(content, /Retained qualification\./);
  }
  assert.match(articles.original, /Hidden claim/, 'The captured article remains unchanged');

  const mapEntry = await page.evaluate(async () => {
    const { renderSnapshot } = await import('/assets/continuous-assurance/views/snapshot.mjs');
    const root = document.querySelector('#continuousAssuranceApp');
    const payload = await (await window.fixtureFetch('/api/design-explorer/continuous-assurance/system')).json();
    return [undefined, []].map(reading => {
      renderSnapshot(root, { ...payload, reading });
      return Boolean(root.querySelector('.ca-page-header a[href*="system-map"]'));
    });
  });
  assert.deepEqual(mapEntry, [false, true]);
  await page.evaluate(async () => {
    const { renderSystemMap } = await import('/assets/continuous-assurance/map/view.mjs');
    history.replaceState(null, '', '/continuous-assurance/system-map/?snapshot_id=review-fixture');
    const nodes = ['a', 'b'].flatMap(id => [
      { id, label: id, node_kind: 'perspective', area_id: id, version: '0.1.0', dependencies: [] },
      { id: `${id}/f`, label: 'Repeated Facet', node_kind: 'facet', facet_kind: 'kind:facet', owner: id },
      { id: `${id}/f/x`, label: 'Repeated Aspect', node_kind: 'aspect', aspect_kind: 'kind:aspect', owner: `${id}/f` },
    ]).map(node => ({ ...node, source_location: null, href: node.node_kind === 'facet'
      ? `/continuous-assurance/facet/?snapshot_id=review-fixture&facet_id=${encodeURIComponent(node.id)}`
      : '/continuous-assurance/' }));
    const payload = { kind: 'continuous-assurance-map', snapshot_id: 'review-fixture', nodes, area_order: ['a', 'b'],
      claims: [{ id: 'cross', source: 'a/f/x', target: 'b/f/x', predicate: 'satisfies', context: 'Fixture relationship' }], facet_kinds: ['a', 'b'].map(perspective => ({ id: 'kind:facet', perspective, label: 'Kind', aspects: [{ id: 'kind:aspect', label: 'Aspect', required: true }] })),
      discovery: ['a', 'b'].map(perspective => ({ perspective, inventory_complete: true, definitions_complete: true, relationships_complete: true, limit_reasons: [], unavailable_perspectives: [], diagnostics: [] })),
      provenance: { repositories: [] }, availability: ['a', 'b'].map(perspective => ({ perspective, available: true })) };
    const originalFetch = window.fetch;
    let catalogRequests = 0;
    window.fetch = (...args) => args[0] === '/api/design-explorer/semantic-areas'
      ? (catalogRequests++, Promise.reject(new Error('Definition catalog is unavailable')))
      : originalFetch(...args);
    const view = renderSystemMap(document.querySelector('#continuousAssuranceApp'), payload, {
      handleApiError: () => false,
      fetchPage: async href => {
        const params = new URL(href, location.href).searchParams;
        if (params.has('facet_id')) {
          const id = params.get('facet_id');
          return { kind: 'continuous-assurance-reading', view: 'facet', snapshot_id: payload.snapshot_id,
            id, label: 'Repeated Facet', complete: true, article: { html: `<p>Captured details for ${id}</p>` } };
        }
        const focus = params.get('focus_id'), operation = params.get('operation');
        if (operation === 'focus' && !nodes.some(n => n.id === focus)) throw new Error('Subject is unavailable in this captured snapshot.');
        const records = (operation === 'children' ? nodes.filter(n => n.owner === focus) : operation === 'focus' ? nodes.filter(n => n.id === focus) : [])
          .map(node => ({ category: 'node', node }));
        return { ...payload, focus_id: focus, nodes, result: { records, complete: true, has_more: false } };
      },
    });
    window.mapReview = { view, nodes, catalogRequests };
    window.fetch = originalFetch;
  });
  // The map can start without fetching the optional definition catalog.
  assert.equal(await page.evaluate(() => window.mapReview.catalogRequests), 0);
  await page.click('.map-overview-pane [data-map-focus="Fit"]');
  await page.$eval('#systemMapCanvas', node => node.focus());
  await page.keyboard.press('ArrowRight'); await page.keyboard.press('f');
  await page.waitForSelector('#systemMapCanvas [data-toggle-facet="a"]');
  assert.equal(await page.$$eval('#systemMapCanvas .map-facet', nodes => nodes.length), 2);
  assert.equal(await page.$('#systemMapCanvas .map-aspect'), null);
  // Canvas and rail share configured order, including unknown areas appended
  // afterward. Additional areas keep the shared neutral presentation.
  const ordering = await page.evaluate(async () => {
    const { ingest } = await import('/assets/continuous-assurance/map/model.mjs');
    const { areaPalette } = await import('/assets/semantic-model/palette.js');
    const { view } = window.mapReview;
    view.order.splice(0, view.order.length, 'b', 'a');
    const extra = ['z', 'c'].map(id => ({ id, area_id: id, label: id, node_kind: 'perspective', dependencies: [], version: '0.1.0' }));
    ingest(view.scene, { nodes: extra });
    view.payload.availability.push(...extra.map(node => ({ perspective: node.id, available: true })));
    view.draw();
    const result = {
      canvas: view.canvas.layout.frames.map(frame => frame.id),
      rail: [...document.querySelectorAll('.map-perspectives label > span')].map(node => node.textContent),
      color: document.querySelector('#systemMapCanvas .map-perspective[data-facet-id="b"]').style.getPropertyValue('--node-fill'),
      expectedColor: areaPalette(0, 'b').fill,
    };
    for (const node of extra) delete view.scene.nodes[node.id];
    view.payload.availability = view.payload.availability.filter(scope => !extra.some(node => node.id === scope.perspective));
    view.order.splice(0, view.order.length, ...view.payload.area_order);
    ingest(view.scene, { nodes: [] }); view.draw();
    return result;
  });
  assert.deepEqual(ordering.canvas, ['b', 'a', 'c', 'z']);
  assert.deepEqual(ordering.rail, ordering.canvas);
  assert.equal(ordering.color, ordering.expectedColor);
  assert.equal(await page.$('[data-map-focus="Relayout"]'), null);
  // Adjacent Perspectives independently choose one or two columns at the
  // eight-Facet cutoff. Inspect both rendered widths before restoring the fixture.
  await page.evaluate(async () => {
    const { createScene, ingest, expandToFacets } = await import('/assets/continuous-assurance/map/model.mjs');
    const { view } = window.mapReview;
    window.mapReview.beforeColumns = { ...view.scene };
    Object.assign(view.scene, createScene());
    ingest(view.scene, { ...view.payload, nodes: ['a', 'b'].flatMap((id, index) => [
      { ...view.payload.nodes.find(node => node.id === id), label: index ? 'Nine facets' : 'Eight facets' },
      ...Array.from({ length: 8 + index }, (_, i) => ({ id: `${id}/f${i}`, owner: id,
        node_kind: 'facet', facet_kind: `kind${i % 3}`, label: `Facet ${i + 1}` })),
    ]), facet_kinds: ['a', 'b'].flatMap(perspective => Array.from({ length: 3 }, (_, i) => ({
      id: `kind${i}`, perspective, label: `Kind ${i + 1}`, aspects: [],
    }))), claims: [] });
    expandToFacets(view.scene); view.scene.controlsOpen = false; view.scene.inspectorOpen = false;
    view.scene.splitRatio = 65; view.draw();
  });
  await page.evaluate(() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve))));
  await page.evaluate(() => window.mapReview.view.canvas.fit());
  const columns = await page.evaluate(() => {
    const { layout } = window.mapReview.view.canvas;
    return ['a', 'b'].map(id => ({
      columns: new Set(layout.nodes.filter(node => node.node_kind === 'facet-kind' && node.owner === id)
        .map(node => layout.boxes.get(node.id).x)).size,
      facets: layout.nodes.filter(node => node.node_kind === 'facet' && node.owner === id).length,
      width: layout.boxes.get(id).width, height: layout.boxes.get(id).height,
    }));
  });
  assert.deepEqual(columns.map(({ columns, facets }) => [columns, facets]), [[1, 8], [2, 9]]);
  assert(columns[0].width < columns[1].width && columns[0].height > columns[1].height);
  assert.equal(await page.$('#systemMapCanvas [data-map-edge]'), null);
  await page.screenshot({ path: screenshot.replace('.png', '-adaptive-columns.png'), fullPage: true });
  // Empty definitions remain visible without widening one populated kind.
  assert(await page.evaluate(async () => {
    const { ingest } = await import('/assets/continuous-assurance/map/model.mjs');
    const { view } = window.mapReview;
    for (const node of view.scene.facetsByPerspective.b) node.facet_kind = 'kind0';
    ingest(view.scene, { nodes: [] }); view.draw();
    const { layout } = view.canvas;
    const kinds = layout.nodes.filter(node => node.node_kind === 'facet-kind' && node.owner === 'b');
    return view.scene.facetsByPerspective.b.length === 9 && kinds.length === 3
      && new Set(kinds.map(node => layout.boxes.get(node.id).x)).size === 1
      && layout.boxes.get('b').width === layout.boxes.get('a').width;
  }), 'Nine Facets of one kind and two empty kinds must keep a single-column frame');
  await page.evaluate(() => window.mapReview.view.canvas.fit());
  await page.screenshot({ path: screenshot.replace('.png', '-empty-kind-columns.png'), fullPage: true });
  await page.evaluate(() => {
    const { view, beforeColumns } = window.mapReview;
    Object.assign(view.scene, beforeColumns); view.draw();
  });
  await page.evaluate(() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve))));
  // Query availability has diagnostics and dependency blockers, not the
  // compilation/validation fields that belong to the separate build report.
  await page.evaluate(() => {
    const { view } = window.mapReview;
    view.payload.availability.push(
      { perspective: 'unavailable:blocked', available: false, dependencies: ['unavailable:upstream'],
        blocked_dependencies: ['unavailable:upstream'], diagnostics: [{ message: 'An upstream Perspective is unavailable.' }] },
      { perspective: 'unavailable:invalid', available: false, dependencies: [],
        blocked_dependencies: [], diagnostics: [{ message: 'A required declaration is missing.' }] },
      { perspective: 'unavailable:unknown', available: false, dependencies: [],
        blocked_dependencies: [], diagnostics: [] });
    view.draw();
  });
  const unavailable = await page.$$eval('.map-unavailable', nodes => nodes.map(node => node.textContent));
  assert.equal(unavailable.length, 3);
  assert.match(unavailable[0], /Blocked by unavailable dependencies: unavailable:upstream/);
  assert.match(unavailable[0], /An upstream Perspective is unavailable\./);
  assert.match(unavailable[1], /A required declaration is missing\./);
  assert.equal(unavailable[2], 'unavailable:unknown · Unavailable');
  assert(unavailable.every(text => !/undefined|Compilation:|Validation:/.test(text)));
  assert.equal(await page.$$('.map-perspectives label').then(nodes => nodes.length), 2);
  assert(await page.evaluate(() => {
    const { view } = window.mapReview;
    const ratio = view.scene.viewBox.height / view.scene.viewBox.width;
    for (const id of ['a', 'b']) for (const width of [500, 6000]) {
      view.scene.viewBox.width = width;
      view.scene.viewBox.height = width * ratio;
      view.canvas.focus(id);
      const frame = view.canvas.layout.boxes.get(id), viewport = view.scene.viewBox;
      if (viewport.x >= frame.x || viewport.x + viewport.width <= frame.x + frame.width) return false;
    }
    view.canvas.fit();
    return true;
  }), 'Perspective focus must include both internal columns even from a tightly zoomed viewport');
  await page.evaluate(() => {
    const { view } = window.mapReview;
    view.payload.availability = view.payload.availability.filter(scope => scope.available);
    // Exercise disclosure starting from an explicitly collapsed scene.
    view.scene.expanded = [];
    view.draw();
  });
  await page.$eval('#systemMapCanvas [data-facet-header="a"]', node => node.focus());
  await page.keyboard.press('Enter');
  await page.$eval('#systemMapCanvas [data-toggle-facet="a"]', node => node.focus());
  await page.keyboard.press('Enter');
  await page.waitForSelector('.map-facet-kind');
  assert.equal(await page.$('.map-stats'), null);
  assert.equal(await page.evaluate(() => document.activeElement?.getAttribute('data-toggle-facet')), 'a');
  assert.equal(new URL(page.url()).searchParams.get('focus_id'), 'a');
  await page.keyboard.press('Space');
  assert.equal(await page.evaluate(() => document.activeElement?.getAttribute('data-toggle-facet')), 'a');
  assert.equal(await page.$('.map-facet-kind'), null);

  // Overview disclosure never draws arrows. Connections retain their original
  // Aspect endpoints independently of the overview's closed kinds.
  await page.evaluate(() => { const { view } = window.mapReview; view.toggle('a'); view.toggle('b'); view.select('a/f'); });
  assert.equal(await page.$('#systemMapCanvas .map-facet'), null);
  assert.equal(await page.$('#systemMapCanvas [data-map-edge], #systemMapCanvas marker'), null);
  assert.equal(await page.$('[data-map-focus="dependencies"]'), null);
  await page.$eval('#selectedConnectionsCanvas [data-facet-header="b/f"]', node => node.focus());
  await page.keyboard.press('Enter');
  const connection = '#selectedConnectionsCanvas [data-map-edge="summary"]';
  assert.equal(await page.$$(connection).then(nodes => nodes.length), 1);
  assert(await page.$(connection + ' .edge-path.derived'));
  assert.equal(await page.$eval(connection, node => node.getAttribute('aria-label')), 'summary: a · Repeated Facet satisfies b · Repeated Facet · Derived from 1 aspect relationship');
  assert.match(await page.$eval(connection + ' title', node => node.textContent), /a · Repeated Facet · Repeated Aspect → satisfies → b · Repeated Facet · Repeated Aspect/);
  await page.$eval(connection, node => node.focus());
  assert.equal(await page.$eval('#selectedConnectionsCanvas .edge-label[visibility="visible"]', node => node.textContent), 'satisfies');
  await page.keyboard.press('Enter');
  assert.equal(await page.$$('.map-claim').then(nodes => nodes.length), 1);
  assert.equal(await page.$eval('.map-claim [data-map-focus="source"]', node => node.textContent), 'a · Repeated Facet · Repeated Aspect');
  assert.equal(await page.$eval('[data-map-focus="edge-source"]', node => node.textContent), 'a · Repeated Facet');
  assert.equal(await page.$eval('[data-map-focus="edge-target"]', node => node.textContent), 'b · Repeated Facet');
  assert.match(await page.$eval('.map-inspector', node => node.textContent), /original endpoints/);
  await page.evaluate(() => window.mapReview.view.connectionCanvas.fit());
  await page.screenshot({ path: screenshot.replace('.png', '-facet-rollups.png'), fullPage: true });
  await page.click('[data-map-focus="edge-target"]');
  assert.equal(await page.$eval('.map-inspector h2', node => node.textContent), 'Repeated Facet');
  assert.equal(await page.evaluate(() => window.mapReview.view.scene.connectionRoot), 'a/f');
  assert.equal(await page.$('#selectedConnectionsCanvas [data-toggle-facet]'), null);
  await page.evaluate(() => window.mapReview.view.show('b/f/x'));
  assert(await page.$('#systemMapCanvas .selected[data-facet-id="b/f"]'));
  assert.equal(await page.$eval('.map-inspector h2', node => node.textContent), 'Repeated Aspect');
  assert.equal(await page.$('.map-inspector [data-map-focus="pin"]'), null);

  // Subject details retain their source and navigation without relationship
  // lists, and inspection preserves disclosure and Perspective visibility.
  const visibility = await page.evaluate(() => {
    const { view } = window.mapReview;
    view.scene.hiddenPerspectives = ['b'];
    view.select(JSON.stringify(['facet-kind', 'a', 'kind:facet']));
    return { expanded: view.scene.expanded, hidden: view.scene.hiddenPerspectives };
  });
  for (const id of ['a', JSON.stringify(['facet-kind', 'a', 'kind:facet']), 'a/f', 'a/f/x']) {
    await page.evaluate(id => window.mapReview.view.select(id, { inspectOnly: true }), id);
    assert.equal(await page.$('.map-inspector .map-claims, .map-inspector [data-map-focus="Incoming"], .map-inspector [data-map-focus="Outgoing"], .map-inspector [data-map-focus="Both directions"]'), null);
    assert.equal(await page.$$eval('.map-inspector h3', nodes => nodes.some(node => node.textContent === 'Relationships')), false);
    assert.equal(await page.$('.map-inspector [data-map-read]'), null);
    assert(await page.$('.map-inspector .map-source'));
    assert.deepEqual(await page.evaluate(() => ({ expanded: window.mapReview.view.scene.expanded,
      hidden: window.mapReview.view.scene.hiddenPerspectives })), visibility);
  }

  // The URL names a kind's Perspective or a connection's last focused subject.
  // Those valid saved selections must survive return without becoming that node.
  for (const selection of ['kind', 'connection']) {
    const restored = await page.evaluate(async selection => {
      const { view } = window.mapReview;
      if (selection === 'kind') {
        view.select(JSON.stringify(['facet-kind', 'a', 'kind:facet']));
        view.toggle('a');
      } else {
        view.show('a/f/x'); view.show('b/f/x');
        view.select('a/f'); view.draw();
        view.select('b/f', { inspectOnly: true, viewport: 'connections' });
        view.inspectEdge(view.connectionCanvas.edges[0]);
      }
      const before = JSON.stringify([view.scene.selected, view.scene.expanded, view.scene.viewBox]);
      await view.start();
      return before === JSON.stringify([view.scene.selected, view.scene.expanded, view.scene.viewBox]);
    }, selection);
    assert(restored, `The saved ${selection} selection should survive return`);
  }

  // Returning to the same selection preserves deliberate visibility choices.
  // A different URL focus still reveals its containing frames.
  for (const hiddenBy of ['perspective', 'kind']) {
    const retained = await page.evaluate(async hiddenBy => {
      const { view } = window.mapReview;
      view.show('b/f/x');
      if (hiddenBy === 'perspective') view.scene.hiddenPerspectives = ['b'];
      else view.scene.expanded = view.scene.expanded.filter(id => id !== JSON.stringify(['facet-kind', 'b', 'kind:facet']));
      view.draw();
      const before = JSON.stringify([view.scene.expanded, view.scene.hiddenPerspectives, view.scene.viewBox]);
      await view.start();
      return before === JSON.stringify([view.scene.expanded, view.scene.hiddenPerspectives, view.scene.viewBox]);
    }, hiddenBy);
    assert(retained);
    assert.equal(await page.$('#systemMapCanvas [data-facet-header="b/f"]'), null);
    await page.evaluate(async () => {
      const { view } = window.mapReview;
      const url = new URL(location.href); url.searchParams.set('focus_id', 'a/f/x');
      history.replaceState(null, '', url); await view.start();
    });
    assert(await page.$('#systemMapCanvas [data-facet-header="a/f"]'));
  }
  await page.evaluate(() => window.mapReview.view.show('b/f/x'));

  // A focus outside the overview gets a lookup. A rejected lookup leaves the
  // map usable and identifies the missing subject instead of silently ignoring it.
  await page.evaluate(async () => window.mapReview.view.show('unavailable/subject'));
  assert.match(await page.$eval('.map-status', node => node.textContent), /unavailable\/subject: Subject is unavailable/);
  assert(await page.$('#systemMapCanvas [data-facet-header="b/f"]'));
  await page.evaluate(() => { const { view } = window.mapReview; view.runs.clear(); view.renderStatus(); });
  const focused = await page.evaluate(async () => {
    const { view } = window.mapReview;
    delete view.scene.nodes['b/f/x'];
    const { ingest } = await import('/assets/continuous-assurance/map/model.mjs');
    ingest(view.scene, { nodes: [] }); view.draw();
    await view.start();
    return view.scene.selected.id;
  });
  assert.equal(focused, 'b/f/x');
  assert(await page.$('#systemMapCanvas [data-facet-header="b/f"]'));

  // Immutable snapshot qualifications do not offer a retry that returns the
  // same limits; transient request failures still have their separate Retry.
  await page.evaluate(() => {
    const { view } = window.mapReview;
    view.scene.discovery.a.inventory_complete = false;
    view.scene.discovery.a.definitions_complete = false;
    view.renderStatus();
  });
  assert.match(await page.$eval('.map-status', node => node.textContent), /incomplete for this captured snapshot/);
  assert.equal(await page.$('.map-status button'), null);
  await page.evaluate(() => {
    const { view } = window.mapReview;
    view.scene.discovery.a.inventory_complete = true;
    view.scene.discovery.a.definitions_complete = true;
    view.renderStatus();
  });

  const shortcuts = await page.$eval('#systemMapCanvas', svg => {
    svg.focus();
    return ['metaKey', 'ctrlKey', 'altKey'].flatMap(modifier => ['f', '=', '-', '+', 'ArrowRight'].map(key => {
      const event = new KeyboardEvent('keydown', { key, [modifier]: true, bubbles: true, cancelable: true });
      svg.dispatchEvent(event); return event.defaultPrevented;
    }));
  });
  assert(shortcuts.every(prevented => !prevented));

  await page.evaluate(async () => { const { view } = window.mapReview; view.select(JSON.stringify(['facet-kind', 'a', 'kind:facet'])); });
  // A nested request keeps aria-busy true after its outer operation completes.
  await page.evaluate(async () => {
    const { view } = window.mapReview;
    await view.run(async () => { window.mapReview.pending = view.run(() => new Promise(resolve => { window.mapReview.finish = resolve; })); });
  });
  assert.equal(await page.$eval('.ca-system-map', node => node.getAttribute('aria-busy')), 'true');
  await page.type('.map-inspector input[type="search"]', 'Repeat');
  await page.$eval('.map-inspector input[type="search"]', input => input.setSelectionRange(2, 4));
  await page.evaluate(async () => { window.mapReview.finish(); await window.mapReview.pending; });
  assert.deepEqual(await page.evaluate(() => ({ value: document.activeElement.value, start: document.activeElement.selectionStart,
    end: document.activeElement.selectionEnd, key: document.activeElement.dataset.mapFocus })),
  { value: 'Repeat', start: 2, end: 4, key: 'child-search' });
  assert.equal(await page.$eval('.ca-system-map', node => node.getAttribute('aria-busy')), 'false');

  // A successful concurrent operation must not erase a failure or its Retry action.
  await page.evaluate(async () => {
    const { view } = window.mapReview;
    let attempts = 0;
    await view.run(async () => { if (!attempts++) throw new Error('Fixture failure'); }, 'Browse A');
    await view.run(async () => {}, 'Browse B');
  });
  assert.match(await page.$eval('.map-status', node => node.textContent), /Browse A: Fixture failure/);
  await page.click('.map-status button');
  await page.waitForFunction(() => document.querySelector('.map-status').textContent === '');

  await page.evaluate(() => {
    const { view } = window.mapReview;
    view.persistence.flush();
    const original = view.persistence.storage;
    view.persistence.storage = { setItem() { throw new Error('QuotaExceededError'); }, removeItem: key => original.removeItem(key) };
    view.scene.viewBox.x += 1;
    view.persistence.flush();
    window.mapReview.restoreStorage = () => { view.persistence.storage = original; };
  });
  assert.match(await page.$eval('.map-status', node => node.textContent), /could not save the current map/);
  assert.equal(await page.evaluate(() => sessionStorage.getItem(window.mapReview.view.persistence.key)), null);
  await page.evaluate(() => window.mapReview.restoreStorage());
  await page.click('.map-status button');
  await page.waitForFunction(() => document.querySelector('.map-status').textContent === '');
  assert(await page.evaluate(() => Boolean(sessionStorage.getItem(window.mapReview.view.persistence.key))));

  // While the inspector is hidden, the selected Facet needs no article. A late
  // response for that Facet cannot replace a newer selection, even after Retry.
  await page.click('[data-map-focus="Inspector"]');
  const hiddenRequests = await page.evaluate(() => {
    const state = window.mapReview, { view } = state;
    const fetchPage = view.services.fetchPage;
    const requests = state.articleRequests = [];
    view.services.fetchPage = async href => {
      const id = new URL(href, location.origin).searchParams.get('facet_id');
      requests.push(id);
      if (id === 'a/f') await new Promise(resolve => { state.releaseArticle = resolve; });
      if (id === 'b/f' && requests.filter(item => item === id).length === 1) throw new Error('Facet request interrupted.');
      return fetchPage(href);
    };
    state.restoreFetch = () => { view.services.fetchPage = fetchPage; };
    view.select('a/f');
    return requests.length;
  });
  assert.equal(hiddenRequests, 0);
  await page.click('[data-map-focus="Inspector"]');
  await page.waitForSelector('.map-inspector [aria-busy="true"]');
  await page.evaluate(() => {
    const { view } = window.mapReview;
    view.renderSelection(); view.select('b/f');
  });
  const retry = '.map-inspector .ca-inline-facet-error button';
  await page.waitForSelector(retry);
  assert.match(await page.$eval('.ca-inline-facet-error', node => node.textContent), /Facet request interrupted/);
  await page.click(retry);
  await page.waitForSelector('.map-inspector article');
  await page.evaluate(() => { window.mapReview.releaseArticle(); window.mapReview.restoreFetch(); });
  assert.equal(await page.$eval('.map-inspector article', node => node.textContent), 'Captured details for b/f');
  assert.deepEqual(await page.evaluate(() => window.mapReview.articleRequests), ['a/f', 'b/f', 'b/f']);
}
