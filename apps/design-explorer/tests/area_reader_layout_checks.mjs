// Browser layout regressions for the Semantic Area reader and neighboring tabs.
// Real catalog definitions exercise short desktop outlines, phone navigation,
// visible diagnostics, and the existing Graphs/Models panel presentation.
import assert from "node:assert/strict";

export async function verifyAreaReaderLayout(page, area) {
  const original = new URL(page.url());
  const facets = area.definition.facet_kinds;
  const location = facet => {
    const url = new URL(original.origin + original.pathname);
    url.searchParams.set('facet', facet);
    return url.href;
  };
  const choose = async id => {
    const selector = `.area-reader-sidebar [data-facet-id="${id}"]`;
    await page.$eval(selector, node => node.scrollIntoView({block: "center"}));
    await page.click(selector);
    await page.waitForFunction(id => document.querySelector('.area-reader-article')?.dataset.facetId === id, {}, id);
  };
  const headingIsVisible = async () => {
    assert.ok(await page.$eval('.area-reader-article h2', heading => {
      const box = heading.getBoundingClientRect();
      const header = parseFloat(getComputedStyle(document.documentElement).getPropertyValue('--design-explorer-theme-header-height')) || 58;
      return box.top >= header && box.bottom <= window.innerHeight;
    }));
  };

  await page.setViewport({ width: 1280, height: 260 });
  const busiest = facets.reduce((best, facet) => facet.aspects.length > best.aspects.length ? facet : best);
  await page.goto(location(busiest.id));
  await page.waitForSelector('.area-reader-article');
  const outline = await page.$eval('.area-reader-sidebar', node => ({
    bottom: node.getBoundingClientRect().bottom,
    height: node.clientHeight,
    contentHeight: node.scrollHeight,
    overflow: getComputedStyle(node).overflowY,
  }));
  assert.ok(outline.bottom <= 260);
  assert.ok(outline.contentHeight > outline.height, 'A short desktop viewport exercises independent outline scrolling');
  assert.equal(outline.overflow, 'auto');
  const pageScroll = await page.evaluate(() => window.scrollY);
  const lastLink = await page.$(`.area-reader-sidebar [data-facet-id="${facets.at(-1).id}"]`);
  await lastLink.focus();
  assert.ok(await lastLink.evaluate(node => node.getBoundingClientRect().bottom <= window.innerHeight));
  assert.equal(await page.evaluate(() => window.scrollY), pageScroll);

  await page.setViewport({ width: 390, height: 760 });
  await page.goto(location(facets[0].id));
  await page.waitForSelector('.area-reader-article');
  await choose(facets[1].id);
  await headingIsVisible();
  await page.click('.area-reader-footer [data-read-kind]');
  await page.waitForFunction(id => document.querySelector('.area-reader-article')?.dataset.facetId === id, {}, facets[2].id);
  await headingIsVisible();
  assert.equal(await page.$eval('.area-reader-sidebar', node => getComputedStyle(node).maxHeight), 'none');
  await page.goto(location('unavailable-kind'));
  await page.waitForSelector('.area-reader-status:not([hidden])');
  assert.ok(await page.$eval('.area-reader-status', node => {
    const box = node.getBoundingClientRect();
    return box.top >= 58 && box.bottom <= window.innerHeight;
  }));

  await page.setViewport({ width: 1600, height: 1000 });
  for (const tab of ['areaGraphsTab']) {
    await page.click(`#${tab}`);
    assert.ok(await page.$eval('.workspace-panel', node => {
      const style = getComputedStyle(node);
      return style.backgroundColor !== 'rgba(0, 0, 0, 0)' && parseFloat(style.borderLeftWidth) > 0
        && style.boxShadow !== 'none' && style.overflow === 'hidden';
    }));
  }
  await page.goto(original.href);
  await page.waitForSelector('.area-reader-article');
}
