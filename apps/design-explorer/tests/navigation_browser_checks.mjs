// The Semantic Area browser suite uses verifyNavigationShell on the catalog and reader.
// Both that suite and the System Map suite use verifyGraphPaneDividers on their real graph pages.
import assert from "node:assert/strict";

async function dragDivider(page, selector, delta) {
  const grip = await (await page.$(selector)).boundingBox();
  const x = grip.x + grip.width / 2;
  const y = grip.y + grip.height / 2;
  await page.mouse.move(x, y);
  await page.mouse.down();
  await page.mouse.move(x + delta, y, { steps: 4 });
  await page.mouse.up();
}

export async function verifyGraphPaneDividers(page, { left, right, center, minCenter, threeColumnWidth }) {
  const divider = id => `[role="separator"][aria-controls="${id}"]`;
  const width = id => page.$eval(`#${id}`, node => node.offsetWidth);
  const viewport = page.viewport();
  const initialLeft = await width(left), initialRight = await width(right);

  await page.focus(divider(left));
  await page.keyboard.press("ArrowRight");
  assert.equal(await width(left), initialLeft + 16);
  assert.equal(await width(right), initialRight);
  await page.focus(divider(right));
  await page.keyboard.press("ArrowRight");
  assert.equal(await width(right), initialRight - 16);
  await dragDivider(page, divider(right), -600);
  const widestRight = await width(right);
  assert.equal(widestRight, Number(await page.$eval(divider(right), node => node.ariaValueMax)));
  assert.equal(await width(left), initialLeft + 16);

  await page.focus(divider(left));
  await page.keyboard.press("End");
  await page.setViewport({ ...viewport, width: threeColumnWidth });
  await page.waitForFunction((selector, minimum) =>
    document.querySelector(selector).clientWidth >= minimum && document.documentElement.scrollWidth <= innerWidth,
  {}, center, minCenter);
  assert.equal(await width(right), Number(await page.$eval(divider(right), node => node.ariaValueNow)));

  await page.setViewport({ ...viewport, width: 900 });
  assert.ok(await page.$eval(divider(left), node => node.offsetWidth > 0));
  assert.equal(await page.$eval(divider(right), node => node.offsetWidth), 0);
  await page.setViewport({ ...viewport, width: 390 });
  assert.equal(await page.$eval(divider(left), node => node.offsetWidth), 0);
  assert.equal(await page.$eval(divider(right), node => node.offsetWidth), 0);

  await page.setViewport(viewport);
  await page.waitForFunction((id, expected) => document.getElementById(id).offsetWidth === expected, {}, right, widestRight);
  await page.setViewport({ ...viewport, width: threeColumnWidth });
  await page.waitForFunction((id, wide) => document.getElementById(id).offsetWidth < wide, {}, right, widestRight);
  await page.focus(divider(left));
  await page.keyboard.press("Home");
  const narrowLeft = await width(left);
  await page.focus(divider(right));
  await page.keyboard.press("End");
  assert.equal(await width(left), narrowLeft, "Widening the inspector preserves the controls width");
  assert.equal(await page.$eval(center, node => node.offsetWidth), minCenter, "The inspector can use all space the graph can spare");

  await page.click(divider(right), { count: 2 });
  await page.focus(divider(left));
  await page.keyboard.press("Enter");
  assert.deepEqual(await page.evaluate(ids => ids.map(id => sessionStorage.getItem(`design-explorer.pane-width.${id}`)), [left, right]), [null, null]);
  await page.setViewport({ ...viewport, width: 900 });
  await page.waitForFunction((id, desktopWidth) => {
    const pane = document.getElementById(id);
    const responsiveWidth = parseFloat(getComputedStyle(pane.parentElement).getPropertyValue("--left-pane-default"));
    return pane.offsetWidth === responsiveWidth && responsiveWidth !== desktopWidth;
  }, {}, left, initialLeft);
  await page.setViewport(viewport);
  await page.waitForFunction((id, expected) => document.getElementById(id).offsetWidth === expected, {}, left, initialLeft);
  assert.equal(await width(left), initialLeft);
  assert.equal(await width(right), initialRight);
}

export async function verifyNavigationShell(page) {
  const sectionSwitchFits = () => {
    const header = document.querySelector('.design-explorer-theme-header').getBoundingClientRect();
    const links = [...document.querySelectorAll('.design-explorer-theme-header .design-explorer-theme-switch a')];
    return links.length === 2 && links.every(node => {
      const box = node.getBoundingClientRect();
      return box.left >= 0 && box.right <= innerWidth && box.top >= header.top && box.bottom <= header.bottom;
    });
  };
  assert.ok(await page.evaluate(sectionSwitchFits), 'Both section links remain in the desktop header');
  assert.equal(await page.$$eval('.area-card .design-explorer-area-icon', nodes => nodes.length),
    await page.$$eval('.area-card', nodes => nodes.length));
  await Promise.all([page.waitForNavigation(), page.click('.area-card h3 a')]);
  await page.waitForSelector('.design-explorer-context-navigation a[aria-current="page"]');
  assert.equal(await page.$('.design-explorer-sidebar .design-explorer-theme-switch'), null);
  assert.ok(await page.$eval('.design-explorer-sidebar', sidebar => {
    const box = sidebar.getBoundingClientRect();
    const main = document.querySelector('main').getBoundingClientRect();
    return box.width >= 220 && box.right <= main.left && box.bottom <= innerHeight;
  }));
  const divider = '[role="separator"][aria-controls="designExplorerNavigation"]';
  const sidebarWidth = () => page.$eval('.design-explorer-sidebar', node => node.offsetWidth);
  const initialWidth = await sidebarWidth();
  await dragDivider(page, divider, 60);
  assert.equal(await sidebarWidth(), initialWidth + 60);
  await page.keyboard.press('ArrowLeft');
  assert.equal(await sidebarWidth(), initialWidth + 44);
  await page.keyboard.press('Home');
  assert.equal(await sidebarWidth(), Number(await page.$eval(divider, node => node.ariaValueMin)));
  await page.keyboard.press('End');
  const wide = await sidebarWidth();
  assert.equal(wide, Number(await page.$eval(divider, node => node.ariaValueMax)));
  await page.setViewport({ width: 800, height: 760 });
  await page.waitForFunction(wide => document.querySelector('.design-explorer-sidebar').offsetWidth < wide, {}, wide);
  assert.ok(await page.$eval('.design-explorer-browse-layout', node =>
    node.clientWidth - node.querySelector('aside').offsetWidth - node.querySelector('[role="separator"]').offsetWidth >= 460));
  await page.setViewport({ width: 390, height: 760 });
  assert.equal(await page.$eval(divider, node => node.getClientRects().length), 0);
  assert.ok(await page.evaluate(sectionSwitchFits), 'Both section links remain visible above the phone drawer');
  assert.equal(await page.$eval('.design-explorer-sidebar', node => getComputedStyle(node).display), 'none');
  await page.click('.design-explorer-navigation-toggle');
  assert.equal(await page.$eval('.design-explorer-navigation-toggle', node => node.getAttribute('aria-expanded')), 'true');
  await page.keyboard.press('Escape');
  assert.equal(await page.$eval('.design-explorer-navigation-toggle', node => node === document.activeElement), true);
  assert.equal(await page.$eval('.design-explorer-navigation-toggle', node => node.getAttribute('aria-expanded')), 'false');
  await page.click('.design-explorer-navigation-toggle');
  assert.ok(await page.$eval('.design-explorer-sidebar', sidebar => {
    return sidebar.scrollWidth <= sidebar.clientWidth
      && sidebar.getBoundingClientRect().top >= document.querySelector('.design-explorer-theme-header').getBoundingClientRect().bottom;
  }), 'The phone drawer fits beneath the header');
  const outsideDrawer = await page.$eval('.design-explorer-sidebar', sidebar => {
    const drawer = sidebar.getBoundingClientRect();
    const header = document.querySelector('.design-explorer-theme-header').getBoundingClientRect();
    return { x: (drawer.right + innerWidth) / 2, y: header.bottom + 32 };
  });
  assert.ok(await page.evaluate(({ x, y }) => {
    const target = document.elementFromPoint(x, y);
    return target && !target.closest('.design-explorer-sidebar, .design-explorer-theme-header');
  }, outsideDrawer), 'The dismissal click reaches the page outside both header and drawer');
  await page.mouse.click(outsideDrawer.x, outsideDrawer.y);
  assert.equal(await page.$eval('.design-explorer-navigation-toggle', node => node.getAttribute('aria-expanded')), 'false');

  // Larger text must grow the header and move the drawer by the same amount.
  const originalHeight = await page.$eval('.design-explorer-theme-header', node => node.getBoundingClientRect().height);
  const enlargedText = await page.addStyleTag({ content: '.design-explorer-theme-header a, .design-explorer-navigation-toggle { font-size: 24px !important; }' });
  await page.click('.design-explorer-navigation-toggle');
  await page.waitForFunction(height => {
    const header = document.querySelector('.design-explorer-theme-header').getBoundingClientRect();
    const drawer = document.querySelector('.design-explorer-sidebar').getBoundingClientRect();
    return header.height > height && Math.abs(header.bottom - drawer.top) < 1 && Math.abs(drawer.bottom - innerHeight) < 1;
  }, {}, originalHeight);
  assert.ok(await page.evaluate(sectionSwitchFits), 'Enlarged section labels remain inside the header');
  assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
  await enlargedText.evaluate(node => node.remove());
  await page.waitForFunction(height => {
    const header = document.querySelector('.design-explorer-theme-header').getBoundingClientRect();
    return header.height === height && Math.abs(header.bottom - document.querySelector('.design-explorer-sidebar').getBoundingClientRect().top) < 1;
  }, {}, originalHeight);
  await page.keyboard.press('Escape');
  await page.click('.design-explorer-navigation-toggle');
  await Promise.all([page.waitForNavigation(), page.click('.design-explorer-context-navigation a:not([aria-current])')]);
  await page.waitForSelector('.design-explorer-context-navigation a[aria-current="page"]');
  assert.equal(await page.$eval('.design-explorer-context-navigation a[aria-current="page"]', node => new URL(node.href).pathname), new URL(page.url()).pathname);
  assert.ok(await page.$$eval('.design-explorer-context-navigation a', nodes => nodes.length > 1));
  assert.match(new URL(page.url()).pathname, /^\/semantic-areas\/area:/);
  assert.equal(await page.$eval('.design-explorer-navigation-toggle', node => node.getAttribute('aria-expanded')), 'false');
  assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
  await page.setViewport({ width: 1600, height: 1000 });
  // The destination reader has a fresh divider and must recover the previous reader's width from tab storage.
  await page.waitForFunction(width => document.querySelector('.design-explorer-sidebar').offsetWidth === width, {}, wide);
  const errors = await page.evaluateHandle(() => {
    const messages = [];
    window.addEventListener('error', event => messages.push(event.message));
    return messages;
  });
  for (const width of [900, 850, 800, 780, 1200, 820]) {
    await page.setViewport({ width, height: 1000 });
    await page.waitForFunction((selector, wide) => {
      const grip = document.querySelector(selector);
      const expected = Math.min(wide, grip.parentElement.clientWidth - grip.offsetWidth - 460);
      return document.querySelector('.design-explorer-sidebar').offsetWidth === expected && Number(grip.ariaValueNow) === expected;
    }, {}, divider, wide);
  }
  assert.deepEqual(await errors.jsonValue(), [], 'Refitting the sidebar while article text wraps emits no window errors');
  await page.focus(divider);
  await page.keyboard.press('Enter');
  assert.equal(await sidebarWidth(), initialWidth);
  const storageKey = 'design-explorer.pane-width.designExplorerNavigation';
  assert.equal(await page.evaluate(key => sessionStorage.getItem(key), storageKey), null);

  await page.evaluate(key => sessionStorage.setItem(key, '9999'), storageKey);
  await page.setViewport({ width: 1600, height: 1000 });
  await page.reload();
  await page.waitForSelector('.design-explorer-sidebar');
  assert.equal(await sidebarWidth(), initialWidth, 'A new document ignores an out-of-range width');
  await page.evaluate(key => sessionStorage.removeItem(key), storageKey);
  await Promise.all([page.waitForNavigation(), page.click('.breadcrumb a')]);
  await page.waitForSelector('.area-card');
}
