// Qualify compact model navigation and inline reading through real HTTP in Chrome.
// The maintained parcel desk supplies every Facet kind across the six Perspectives.
import { openExplorer } from "./browser_session.mjs";
import assert from "node:assert/strict";
import { launch } from "puppeteer";

const [url, launchFile, executablePath] = process.argv.slice(2);
const browser = await launch({ executablePath, headless: true,
  args: ["--disable-background-networking"] });
try {
  const page = await browser.newPage();
  await openExplorer(page, launchFile);
  const errors = [];
  page.on("pageerror", error => errors.push(error.message));
  const names = ["domain", "architecture", "subsystem-design", "subsystem-interfaces", "state-management", "verification"];
  await page.setViewport({ width: 1280, height: 900 });
  await page.goto(url);
  await page.waitForSelector('.ca-snapshot-perspective');
  assert.deepEqual(await page.$$eval('.ca-snapshot-perspective', nodes => nodes.map(node => node.dataset.perspectiveId)),
    names.map(name => `parcel-desk:${name}`));
  assert.equal(await page.$('nav[aria-label="Perspectives"]'), null);
  assert.match(await page.$eval('.ca-snapshot-source', node => node.textContent), /Modeler: compact revision \d+/);

  for (const [name, count] of [['domain', 6], ['architecture', 3], ['subsystem-design', 3], ['subsystem-interfaces', 2], ['state-management', 1], ['verification', 1]]) {
    await Promise.all([page.waitForNavigation(), page.click(name === "domain" ? '.ca-snapshot-perspective h3 a' : `nav[aria-label="Perspectives"] a[href*="${name}"]`)]);
    await page.waitForSelector('nav[aria-label="Topic types"] button');
    assert.equal(await page.$('#facetKindSelect, .ca-context-bar'), null);
    assert.equal(await page.$eval('.design-explorer-selected-context', node => node.textContent), 'Fictional parcel desk');
    const destination = page.url();
    const options = await page.$$eval('nav[aria-label="Topic types"] button', nodes => nodes.map(node => ({ id: node.dataset.navigationId, label: node.textContent })));
    assert.equal(options.length, count);
    if (name === 'domain') assert.deepEqual(options.map(option => option.label),
      ['Purpose and Scope', 'Intentions', 'Concepts', 'Participants', 'Required capabilities', 'Rules'].map(label => `${label}1`));
    assert.equal(await page.$$eval('nav[aria-label="Topic types"] button', nodes => nodes.length), count);
    for (const option of options) {
      await page.focus(`[data-navigation-id="${option.id}"]`);
      await page.keyboard.press('Enter');
      assert.equal(await page.$eval('.ca-reading-kind h2', node => node === document.activeElement), true,
        'Choosing a topic type moves focus to its heading');
      assert.equal(await page.$eval('.ca-reading-kind', node => node.dataset.facetKind), option.id);
      assert.equal(await page.$eval('nav[aria-label="Topic types"] [aria-current="true"]', node => node.dataset.navigationId), option.id);
      assert.ok(await page.$$eval('.ca-facet-disclosure', nodes => nodes.length));
      await page.click('.ca-facet-disclosure summary');
      await page.waitForSelector('.ca-facet-content article');
      assert.ok((await page.$eval('.ca-facet-content article', node => node.textContent)).trim());
      const headings = await page.$$eval('.ca-facet-content article :is(h2,h3,h4,h5,h6)', nodes => nodes.map(node => node.textContent));
      assert(headings.includes('Evidence'));
      assert(!headings.includes('Relationships'), 'Connections are explored in the graph');
      assert(headings.every(text => !/^[a-z][a-z0-9]*(?:-[a-z0-9]+)*$/.test(text)),
        `Structural names should display in sentence case: ${headings.join(', ')}`);
      if (option.id === 'domain:purpose-and-scope') assert(headings.includes('Scope and exclusions'));
      if (option.id === 'architecture:architectural-participants') {
        assert(headings.includes('Implementation mapping'));
        const values = await page.$$eval('.ca-facet-content article li', items => items.map(item => item.textContent));
        assert(values.includes('Internal') || values.includes('External consumer'));
      }
      if (option.id === 'subsystem-design:local-capabilities') assert(headings.includes('Implementation mapping'));
      if (option.id === 'subsystem-interfaces:exchanges') assert(headings.includes('Sender and receiver'));
      if (option.id === 'state-management:state-elements') assert(headings.includes('Structure and representation'));
      if (option.id === 'verification:tests') {
        assert(headings.includes('Test kind'));
        assert((await page.$$eval('.ca-facet-content article p', nodes => nodes.map(node => node.textContent))).includes('Unit'));
        assert(headings.includes('Test description'));
        assert(headings.includes('Intended focus'));
        assert(!headings.includes('Expected behavior') && !headings.includes('Verification setup'));
      }
      assert.equal(page.url(), destination);
    }
    // The selected topic type and expanded articles survive reload.
    await page.click(`[data-navigation-id="${options[0].id}"]`);
    assert.equal(await page.$eval('.ca-reading-kind', node => node.dataset.facetKind), options[0].id);
    await page.reload();
    await page.waitForSelector('.ca-facet-disclosure[open] article');
    assert.equal(await page.$eval('.ca-reading-kind', node => node.dataset.facetKind), options[0].id);
    await page.setViewport({ width: 390, height: 844 });
    await page.click('.design-explorer-navigation-toggle');
    await page.click(`[data-navigation-id="${options.at(-1).id}"]`);
    assert.equal(await page.$eval('.design-explorer-navigation-toggle', node => node.getAttribute('aria-expanded')), 'false');
    await page.waitForSelector('.ca-facet-content article');
    assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
    await page.setViewport({ width: 1280, height: 900 });
  }
  await Promise.all([page.waitForNavigation(), page.click('[data-design-explorer-theme-link="semantic-areas"]')]);
  await page.waitForSelector('.area-card');
  assert.deepEqual(await page.$$eval('.area-card', nodes => nodes.map(node => node.dataset.areaId)), names.map(name => `area:${name}`));
  await page.goto(url);
  await page.waitForSelector('a[href*="system-map"]');
  await Promise.all([page.waitForNavigation(), page.click('a[href*="system-map"]')]);
  await page.waitForSelector('[data-map-focus="design:low-level"]');
  await page.click('[data-map-focus="design:low-level"]');
  const badge = label => `#selectedConnectionsCanvas [aria-label="Inspect topic: ${label}"] .map-classification-label`;
  await page.waitForSelector(badge('Request handler'));
  assert.equal(await page.$eval(badge('Request handler'), node => node.textContent), 'Internal');
  assert.equal(await page.$eval(badge('Submitting client'), node => node.textContent), 'External consumer');
  const choice = (kind, field, value) => `input[aria-label="${kind}, ${field}, ${value}"]`;
  const internal = choice('Architectural participants', 'Classifications', 'Internal');
  const consumer = choice('Architectural participants', 'Classifications', 'External consumer');
  const requestInterface = '#selectedConnectionsCanvas [aria-label="Inspect topic: Request submission API"]';
  await page.click('[data-map-focus="design:high-level"]');
  await page.click('[data-map-focus="reading-step:interfaces"]');
  assert(await page.$eval(internal, node => node.checked));
  assert.equal(await page.$eval(consumer, node => node.checked), false);
  assert(await page.$(requestInterface));
  assert.equal(await page.$eval(badge('Request submission API'), node => node.textContent), 'API · In-process');
  assert(await page.$eval(badge('Request submission API'), node =>
    node.closest('[data-facet-header]').getAttribute('aria-description').includes('API · In-process')));
  assert(await page.$$eval('#selectedConnectionsCanvas .map-classification-label', nodes => nodes.every(node => {
    const frame = node.closest('[data-facet-header]').querySelector('rect');
    return node.getComputedTextLength() <= Number(frame.getAttribute('width')) - 28;
  })));
  await page.screenshot({ path: '/tmp/design-explorer-classification-captions.png', fullPage: true });
  assert.equal(await page.$(badge('Submitting client')), null);
  assert.match(await page.$eval('.map-design-coverage', node => node.textContent), /1 hidden by classification filters/);
  await page.focus(consumer);
  await page.keyboard.press('Space');
  assert(await page.$eval(consumer, node => node.checked && node === document.activeElement));
  await page.click(internal);
  assert(await page.$(badge('Submitting client')));
  assert.equal(await page.$(requestInterface), null);
  await page.reload();
  await page.waitForSelector(consumer);
  assert.equal(await page.$eval(internal, node => node.checked), false);
  assert(await page.$eval(consumer, node => node.checked));
  assert.equal(await page.$(requestInterface), null);
  await page.click('[data-map-focus="Reset this step"]');
  assert(await page.$(requestInterface));
  assert(await page.$eval(internal, node => node.checked));
  assert.equal(await page.$eval(consumer, node => node.checked), false);
  await page.click('[data-map-focus="reading-step:runtime"]');
  const runtimeChoices = await page.$$eval('input[data-classification-field$="/runtime-kind"]',
    inputs => inputs.map(input => input.getAttribute('aria-label')));
  assert.deepEqual(runtimeChoices, ['Process', 'Thread', 'Concurrent task']
    .map(value => `Runtime units, Runtime kind, ${value}`));
  await page.click('[data-map-focus="design:verification"]');
  const unit = choice('Tests', 'Test kind', 'Unit');
  await page.click(unit);
  assert(await page.$eval('[data-facet-kind="verification:tests"]', node => node.checked));
  assert.match(await page.$eval('.map-design-coverage', node => node.textContent), /^0 of .*hidden by topic type filters · 1 hidden by classification filters\.$/);
  assert.match(await page.$eval('.map-connection-empty', node => node.textContent), /Change a classification under its topic type/);
  await page.click(unit);
  assert(await page.$eval('.map-connection-empty', node => node.hidden));
  await page.click('[data-map-focus="design:domain"]');
  await page.click('[data-map-focus="reading-step:participants"]');
  await page.waitForSelector(badge('Requester'));
  assert.equal(await page.$eval(badge('Requester'), node => node.textContent), 'End user');
  assert.deepEqual(errors, []);
} finally {
  await browser.close();
}
