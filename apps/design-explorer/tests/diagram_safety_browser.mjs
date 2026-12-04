// Exercise the production reader's HTML-parsed srcdoc, including its sandbox
// and meta CSP. Corpus navigation and the XML graph mount have separate suites.
import assert from 'node:assert/strict';
import { launch } from 'puppeteer';

const [base, executablePath] = process.argv.slice(2);
const browser = await launch({ executablePath, headless: true });
try {
  const page = await browser.newPage();
  await page.setViewport({ width: 1280, height: 900 });
  const attempts = [];
  await page.setRequestInterception(true);
  page.on('request', request => {
    if (request.url().includes('capability-probe') || request.url().includes('svg-attack.invalid')) {
      attempts.push(request.url());
      request.abort();
    } else request.continue();
  });
  for (const bypass of [true, false]) {
    await page.setBypassCSP(bypass);
    await page.goto(base, { waitUntil: 'networkidle0' });
    for (const name of ['hostile', 'flowchart', 'state']) {
      await page.evaluate(async name => {
        const { renderReading } = await import('/assets/continuous-assurance/views/reading.mjs');
        const diagram = await (await fetch('/' + name)).json();
        window.__svgExecuted = false;
        renderReading(document.querySelector('main'), {
          id: name, label: name, view: 'diagram', complete: true, snapshot_id: 'probe', diagram,
          context: { system: { id: 'probe', label: 'Probe system' }, area_id: 'area:architecture', version: '1',
            perspective: { id: 'perspective:architecture', label: 'Architecture', href: '/' } },
        }, {});
      }, name);
      const iframe = await page.$('.ca-reading-diagram iframe');
      assert.equal(await iframe.evaluate(node => node.getAttribute('sandbox')), '');
      const frame = await iframe.contentFrame();
      await frame.waitForSelector('svg');
      assert.equal(await frame.$eval('meta[http-equiv="Content-Security-Policy"]', node => node.content),
        "default-src 'none'; style-src 'unsafe-inline'; img-src data:");
      const observed = await frame.evaluate(() => {
        window.__svgExecuted ??= false;
        const svg = document.querySelector('svg');
        for (const node of svg.querySelectorAll('*')) {
          node.dispatchEvent(new Event('load'));
          node.dispatchEvent(new Event('error'));
          // Fragment links in srcdoc inherit the containing page's base URL.
          // Exercise hostile links without replacing the document under observation.
          if (!node.closest('a[href^="#"]')) node.dispatchEvent(new MouseEvent('click', { bubbles: true }));
        }
        return {
          text: svg.textContent,
          bounds: svg.getBoundingClientRect().toJSON(),
          active: document.querySelectorAll('script,iframe,object,embed,img,form,animate,set').length,
          labels: [...svg.querySelectorAll('foreignObject')].filter(node => node.textContent.trim())
            .map(node => node.getBoundingClientRect().toJSON()),
        };
      });
      await new Promise(resolve => setTimeout(resolve, 250));
      assert.equal(await frame.evaluate(() => window.__svgExecuted), false);
      assert.equal(await page.evaluate(() => window.__svgExecuted), false);
      assert.equal(observed.active, 0);
      assert.ok(observed.bounds.width > 0 && observed.bounds.height > 0);
      assert.ok(observed.labels.length > 0);
      assert.ok(observed.labels.every(bounds => bounds.width > 0 && bounds.height > 0));
      if (name === 'hostile') {
        assert.match(observed.text, /Readable/);
        assert.match(observed.text, /日本語/);
        assert.equal(await frame.$eval('a[href="#safe-target"]', node => node.getAttribute('href')), '#safe-target');
      } else {
        assert.match(observed.text, name === 'flowchart' ? /Bold.*日本語.*Beta/s : /Ready.*Working/s);
        assert.ok(await frame.$$eval('[marker-end]', nodes => nodes.some(node => getComputedStyle(node).markerEnd.includes('#'))));
      }
      assert.equal(new URL(page.url()).origin, new URL(base).origin);
      assert.ok(frame.url().startsWith('about:srcdoc'));
      assert.equal((await browser.pages()).length, 2);
      assert.deepEqual(attempts, []);
      await page.$eval('input[aria-label="Diagram zoom"]', node => {
        node.value = 150;
        node.dispatchEvent(new Event('input', { bubbles: true }));
      });
      assert.equal(await page.$eval('.ca-reading-diagram', node => node.style.width), '150%');
      await page.locator('button').filter(node => node.textContent === 'Fit diagram').click();
      assert.equal(await page.$eval('.ca-reading-diagram', node => node.style.width), '100%');
    }
  }
} finally {
  await browser.close();
}
