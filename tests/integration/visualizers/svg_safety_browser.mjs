// Qualify sanitized SVG through graph.js's real DOM import and interaction sink.
import assert from 'node:assert/strict';
import { launch } from 'puppeteer';

const [base, executablePath] = process.argv.slice(2);
const browser = await launch({ executablePath, headless: true });
try {
  const page = await browser.newPage();
  const attempted = [];
  await page.setRequestInterception(true);
  page.on('request', request => {
    if (request.url().includes('capability-probe') || request.url().includes('svg-attack.invalid')) {
      attempted.push(request.url());
      request.abort();
    } else request.continue();
  });
  // This first pass proves the sanitizer without relying on the serving policy.
  for (const bypass of [true, false]) {
    await page.setBypassCSP(bypass);
    await page.goto(base, { waitUntil: 'networkidle0' });
    const response = await page.evaluate(async () => {
      const [{ createDiagramSurface }, { state }] = await Promise.all([
        import('/mermaid-core/graph.js'), import('/mermaid-core/state.js'),
      ]);
      const surface = createDiagramSurface({ onSelect: value => { state.selected = value; } });
      window.surface = surface;
      window.diagramState = state;
      window.__svgExecuted = false;
      const hostile = await (await fetch('/hostile')).json();
      surface.mount(hostile);
      // Fire events and activate surviving links. Any executable sink would be observable.
      for (const node of document.querySelector('svg').querySelectorAll('*')) {
        node.dispatchEvent(new Event('load'));
        node.dispatchEvent(new Event('error'));
        node.dispatchEvent(new MouseEvent('click', { bubbles: true }));
      }
      return { text: document.querySelector('svg').textContent,
        embedded: document.querySelectorAll('iframe,object,embed,img,form,script,animate,set').length };
    });
    await new Promise(resolve => setTimeout(resolve, 250));
    assert.equal(await page.evaluate(() => window.__svgExecuted), false);
    assert.equal(response.embedded, 0);
    assert.match(response.text, /Readable/);
    assert.match(response.text, /日本語/);
    assert.equal(new URL(page.url()).origin, new URL(base).origin);
    assert.deepEqual(attempted, []);
    // Local fragment navigation remains possible, without granting an external URL.
    await page.evaluate(() => document.querySelector('a[href="#safe-target"]').dispatchEvent(
      new MouseEvent('click', { bubbles: true, cancelable: true, view: window })));
    assert.equal(new URL(page.url()).hash, '#safe-target');

    for (const kind of ['flowchart', 'state']) {
      await page.evaluate(async kind => {
        window.surface.mount(await (await fetch('/' + kind)).json());
      }, kind);
      const labels = await page.evaluate(() => [...document.querySelectorAll('[data-node-id]')]
        .map(node => ({ text: node.textContent, bounds: node.getBoundingClientRect().toJSON() })));
      assert.ok(labels.length >= 2);
      assert.ok(labels.every(label => label.bounds.width > 0 && label.bounds.height > 0));
      const node = await page.$('[data-node-id]');
      const id = await node.evaluate(n => n.dataset.nodeId);
      await node.click();
      assert.deepEqual(await page.evaluate(() => window.diagramState.selected), { type: 'node', id });
      await node.evaluate(n => n.focus());
      await page.keyboard.press('Enter');
      assert.deepEqual(await page.evaluate(() => window.diagramState.selected), { type: 'node', id });
      const edge = await page.$('[data-edge-hit-id][tabindex]');
      const edgeId = await edge.evaluate(n => n.dataset.edgeHitId);
      await edge.evaluate(n => n.focus());
      await page.keyboard.press('Enter');
      assert.deepEqual(await page.evaluate(() => window.diagramState.selected), { type: 'edge', id: edgeId });
      assert.ok(await page.evaluate(() => [...document.querySelectorAll('[marker-end]')].some(
        n => getComputedStyle(n).markerEnd.includes('#'))));
      if (kind === 'flowchart') {
        assert.ok(labels.some(label => label.text.includes('日本語')));
        assert.equal(await page.$eval('.selected rect', n => getComputedStyle(n).fill), 'rgb(171, 205, 239)');
        assert.equal(await page.$eval('.selected b', n => getComputedStyle(n).fontWeight), '700');
        const before = await node.evaluate(n => n.getAttribute('transform'));
        const box = await node.boundingBox();
        await page.mouse.move(box.x + box.width / 2, box.y + box.height / 2);
        await page.mouse.down();
        await page.mouse.move(box.x + box.width / 2 + 30, box.y + box.height / 2 + 15, { steps: 4 });
        await page.mouse.up();
        assert.notEqual(await node.evaluate(n => n.getAttribute('transform')), before);
      }
    }
  }
  // Calibrate event execution on the same real sink; CSP blocks the unsanitized control.
  for (const bypass of [true, false]) {
    await page.setBypassCSP(bypass);
    await page.goto(base, { waitUntil: 'networkidle0' });
    const executed = await page.evaluate(async () => {
      const { createDiagramSurface } = await import('/mermaid-core/graph.js');
      window.__svgExecuted = false;
      createDiagramSurface({}).mount({ root_id: 'control', kind: 'sequenceDiagram',
        svg: '<svg xmlns="http://www.w3.org/2000/svg" id="control"><rect width="10" height="10" onclick="window.__svgExecuted=true"/></svg>',
        view_box: { x: 0, y: 0, width: 100, height: 100 }, graph: { nodes: [], edges: [], groups: [] } });
      document.querySelector('rect').dispatchEvent(new MouseEvent('click'));
      return window.__svgExecuted;
    });
    assert.equal(executed, bypass);
  }
} finally {
  await browser.close();
}
