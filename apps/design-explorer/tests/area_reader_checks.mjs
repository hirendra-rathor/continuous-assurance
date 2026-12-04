// Browser checks for the Semantic Area article reader and its local navigation.
// Maintained definitions exercise reading, history, responsive layout, and retained
// disclosures; small in-page substitutes cover unavailable kinds and text escaping.
import assert from "node:assert/strict";

export async function verifyAreaReader(page, area, screenshot) {
  const facets = area.definition.facet_kinds;
  const original = new URL(page.url());
  const selected = () => page.$eval('.area-reader-article', node => node.dataset.facetId);
  const choose = async id => {
    await page.click(`.area-reader-sidebar [data-facet-id="${id}"]`);
    await page.waitForFunction(id => document.querySelector('.area-reader-article')?.dataset.facetId === id, {}, id);
  };
  assert.deepEqual(await page.$$eval('.area-reader-sidebar [data-facet-id]', nodes => nodes.map(node => node.dataset.facetId)), facets.map(facet => facet.id));
  assert.equal(await selected(), facets[0].id);
  assert.equal(await page.$$eval('#areaMetrics, #areaDefinition .definition-field-structure, #areaReader .kind-card', nodes => nodes.length), 0);
  assert.ok(await page.evaluate(() => document.querySelector('#areaDefinition').getBoundingClientRect().bottom
    < document.querySelector('#areaReader').getBoundingClientRect().top));

  for (const width of [1600, 390]) {
    await page.setViewport({ width, height: 1000 });
    const layout = await page.evaluate(() => {
      const nav = document.querySelector('.area-reader-sidebar').getBoundingClientRect();
      const article = document.querySelector('.area-reader-article').getBoundingClientRect();
      return { sideBySide: nav.right < article.left, stacked: nav.bottom <= article.top,
        overflow: document.documentElement.scrollWidth > window.innerWidth };
    });
    assert.equal(layout.overflow, false);
    assert.equal(width === 1600 ? layout.sideBySide : layout.stacked, true);
    const terms = await page.$('.area-reader-heading p');
    assert(await terms.isVisible(), `The formal terms should be readable at ${width}px`);
    assert.match(await terms.evaluate(node => node.innerText), /a topic a facet and a section an aspect/);
  }
  await page.setViewport({ width: 1600, height: 1000 });
  const second = facets[1];
  await (await page.$(`.area-reader-sidebar [data-facet-id="${second.id}"]`)).focus();
  await page.keyboard.press('Enter');
  await page.waitForFunction(id => document.querySelector('.area-reader-article')?.dataset.facetId === id, {}, second.id);
  assert.equal(new URL(page.url()).searchParams.get('facet'), second.id);
  assert.deepEqual(await page.$$eval('.area-reader-aspect', nodes => nodes.map(node => node.dataset.aspectId)), second.aspects.map(aspect => aspect.id));

  const aspect = second.aspects.at(-1);
  await page.click(`.area-reader-sidebar [data-aspect-id="${aspect.id}"]`);
  await page.waitForFunction(id => document.querySelector('.area-reader-sidebar [aria-current="location"]')?.dataset.aspectId === id, {}, aspect.id);
  const directLink = page.url();
  assert.equal(new URL(directLink).searchParams.get('aspect'), aspect.id);
  const firstDisclosure = '.area-reader-fields';
  await page.$eval(firstDisclosure, node => { node.open = true; });
  await page.$eval('.area-reader-article', node => { node.dataset.retained = 'yes'; });
  await choose(facets[0].id);
  await choose(second.id);
  assert.equal(await page.$eval(firstDisclosure, node => node.open), true);
  assert.equal(await page.$eval('.area-reader-article', node => node.dataset.retained), 'yes');
  await page.goBack();
  await page.waitForFunction(id => document.querySelector('.area-reader-article')?.dataset.facetId === id, {}, facets[0].id);
  await page.goForward();
  await page.waitForFunction(id => document.querySelector('.area-reader-article')?.dataset.facetId === id, {}, second.id);
  assert.equal(await page.$eval(firstDisclosure, node => node.open), true);
  const history = await page.evaluate(() => window.history.length);
  await choose(second.id);
  assert.equal(await page.evaluate(() => window.history.length), history);

  await page.goto(directLink);
  await page.waitForSelector('.area-reader-sidebar [aria-current="location"]');
  assert.equal(await selected(), second.id);
  await page.$eval('[data-reader-fields="expand"]', node => node.scrollIntoView({ block: 'center', behavior: 'instant' }));
  await page.click('[data-reader-fields="expand"]');
  assert.equal(await selected(), second.id);
  assert.equal(await page.$$eval('.area-reader-fields, .area-reader-fields details', nodes => nodes.every(node => node.open)), true);
  await page.$eval('[data-reader-fields="collapse"]', node => node.scrollIntoView({ block: 'center', behavior: 'instant' }));
  await page.click('[data-reader-fields="collapse"]');
  assert.equal(await page.$$eval('.area-reader-fields, .area-reader-fields details', nodes => nodes.every(node => !node.open)), true);
  const invalid = new URL(original);
  invalid.searchParams.set('facet', 'unavailable-kind');
  await page.goto(invalid.href);
  await page.waitForSelector('.area-reader-status:not([hidden])');
  assert.match(await page.$eval('.area-reader-status', node => node.textContent), /topic type is unavailable/);
  assert.equal(await selected(), facets[0].id);
  await choose(second.id);
  assert.equal(await page.$eval('.area-reader-status', node => node.hidden), true);

  // External URLs can use literal colons and a different parameter order.
  for (const [query, selector] of [
    [`?facet=${second.id}`, `[data-facet-id="${second.id}"]`],
    [`?aspect=${aspect.id}&facet=${second.id}`, `[data-aspect-id="${aspect.id}"]`],
  ]) {
    await page.goto(`${original.origin}${original.pathname}${query}`);
    await page.waitForSelector(`.area-reader-sidebar ${selector}`);
    const before = await page.evaluate(() => window.history.length);
    await page.click(`.area-reader-sidebar ${selector}`);
    assert.equal(await page.evaluate(() => window.history.length), before);
  }
  await page.goto(`${original.origin}${original.pathname}?aspect=${aspect.id}`);
  await page.waitForSelector('.area-reader-sidebar [aria-current="location"]');
  assert.equal(await selected(), second.id);
  assert.equal(await page.$eval('.area-reader-sidebar [aria-current="location"]', node => node.dataset.aspectId), aspect.id);

  const escaped = await page.evaluate(async area => {
    const { createAreaReader } = await import('/assets/design-explorer/area-reader.js');
    const fixture = structuredClone(area);
    const facet = fixture.definition.facet_kinds[0];
    facet.label = '<img src=x onerror=alert(1)>';
    facet.boundary = '<script>unsafe</script>';
    facet.aspects[0].meaning = '<iframe>unsafe</iframe>';
    facet.aspects = facet.aspects.slice(0, 1);
    facet.aspects[0].fields = facet.aspects[0].fields.slice(0, 1);
    const host = document.createElement('section');
    const reader = createAreaReader(host, fixture, [fixture], () => {});
    reader.open(new URL(window.location.origin));
    const result = { injected: Boolean(host.querySelector('img, script, iframe')), text: host.textContent };
    result.singular = host.querySelector('.area-reader-meta').textContent.endsWith('1 section type')
      && host.querySelector('.area-reader-fields > summary span').textContent === '1 field';
    fixture.definition.facet_kinds = [];
    const empty = document.createElement('section');
    createAreaReader(empty, fixture, [fixture], () => {}).open(new URL(window.location.origin));
    result.empty = empty.textContent.includes('no topic types') && !empty.querySelector('nav');
    return result;
  }, area);
  assert.equal(escaped.injected, false);
  assert.ok(escaped.text.includes('<script>unsafe</script>'));
  assert.equal(escaped.empty, true);
  assert.equal(escaped.singular, true);
  const alternatives = await page.evaluate(async area => {
    const { createAreaReader } = await import('/assets/design-explorer/area-reader.js');
    const fixture = structuredClone(area);
    const facets = fixture.definition.facet_kinds.slice(0, 2);
    const kinds = facets.map(facet => facet.aspects[0].id);
    fixture.definition.predicates = [{ ...fixture.definition.predicates[0], source_kinds: kinds, target_kinds: kinds }];
    const host = document.createElement('section');
    const reader = createAreaReader(host, fixture, [fixture], () => {});
    return facets.map(facet => {
      const url = new URL(window.location.origin);
      url.searchParams.set('facet', facet.id);
      reader.open(url);
      return { count: host.querySelectorAll('.area-reader-relationship').length,
        endpoints: [...host.querySelectorAll('.area-reader-endpoints a')].map(link => new URL(link.href).searchParams.get('aspect')) };
    });
  }, area);
  const permitted = facets.slice(0, 2).map(facet => facet.aspects[0].id);
  assert.deepEqual(alternatives, [0, 1].map(() => ({ count: 1, endpoints: [...permitted, ...permitted] })));
  await page.goto(original.href);
  await page.waitForSelector('.area-reader-article');
  await choose(facets[0].id);
  if (screenshot) await page.screenshot({ path: screenshot.replace(/\.png$/, '-reader.png') });
}

export async function verifyPredicatePresentation(page, areas) {
  const presentation = await page.evaluate(async areas => {
    const { state } = await import('/assets/semantic-model/state.js');
    const { createAreaReader } = await import('/assets/design-explorer/area-reader.js');
    const edge = state.indexes.edges.get(state.selected.id);
    const area = areas.find(area => area.definition?.predicates.some(predicate => predicate.id === edge.relationship_id));
    const facet = area.definition.facet_kinds.find(facet => facet.id === edge.source_id
      || facet.aspects.some(aspect => aspect.id === edge.source_id));
    const host = document.createElement('section');
    const reader = createAreaReader(host, area, areas, () => {});
    const url = new URL(window.location.href);
    url.searchParams.set('facet', facet.id);
    reader.open(url);
    const relationship = [...host.querySelectorAll('.area-reader-relationship')].find(node =>
      [...node.querySelectorAll('dd')].some(value => value.textContent === edge.relationship_id));
    const constraints = root => Object.fromEntries([...root.querySelectorAll('.kv')]
      .map(node => [node.querySelector('dt').textContent, node.querySelector('dd').textContent])
      .filter(([label]) => ['Outgoing count', 'Cross-Perspective claims', 'Cross-repository claims', 'Cycles'].includes(label)));
    return { reader: constraints(relationship), explorer: constraints(document.querySelector('#inspector')),
      direction: relationship.querySelector('.area-reader-endpoints .visually-hidden')?.textContent.trim(),
      hiddenArrow: Boolean(relationship.querySelector('.area-reader-endpoints [aria-hidden="true"]')) };
  }, areas);
  assert.equal(Object.keys(presentation.reader).length, 4);
  assert.deepEqual(presentation.reader, presentation.explorer);
  assert.equal(presentation.direction, 'to');
  assert.equal(presentation.hiddenArrow, true);
}
