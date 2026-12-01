// Chrome follows a conditional Domain concept dependency in a compiled room
// calendar and reads the original claim, evidence reference, and target definition.
import { openExplorer } from "./browser_session.mjs";
import assert from 'node:assert/strict';
import { launch } from 'puppeteer';

const [url, launchFile, executablePath] = process.argv.slice(2);
const browser = await launch({ executablePath, headless: true, args: ['--disable-background-networking'] });
try {
  const page = await browser.newPage();
  await openExplorer(page, launchFile);
  await page.setViewport({ width: 1600, height: 1000 });
  await page.goto(url);
  await page.waitForSelector('a[href*="system-map"]');
  await Promise.all([page.waitForNavigation(), page.click('a[href*="system-map"]')]);
  await page.waitForSelector('[data-map-focus="design:domain"]');
  await page.click('[data-map-focus="design:domain"]');
  await page.click('[data-map-focus="reading-step:concepts"]');
  const canvas = '#selectedConnectionsCanvas';
  const edges = `${canvas} [data-map-edge]`;
  await page.waitForSelector(edges);
  assert.match(await page.$eval('.map-reading-guidance', el => el.textContent), /from a concept to one that helps define it/);
  const cards = await page.$$eval(`${canvas} [data-facet-header]`, nodes => nodes.map(node => node.dataset.facetHeader.split('/').pop()).sort());
  assert.deepEqual(cards, ['calendar-notice', 'recurrence-rule', 'reservation-register', 'room', 'room-reservation', 'time-interval']);
  const arrows = await page.$$eval(edges, nodes => nodes.map(node => node.getAttribute('aria-label').split(' · ')[0]).sort());
  assert.deepEqual(arrows, ['summary: Reservation register builds upon Room reservation',
    ...['Recurrence rule', 'Room', 'Time interval'].map(target => `summary: Room reservation builds upon ${target}`)]);

  const recurring = edges + '[aria-label*="builds upon Recurrence rule"]';
  await page.$eval(recurring, el => el.focus());
  assert.match(await page.$eval(`${canvas} .edge-label[visibility="visible"]`, el => el.textContent), /builds upon/);
  await page.keyboard.press('Enter');
  assert.equal(await page.$eval('.map-inspector h2', el => el.textContent), 'builds upon');
  const explanation = await page.$eval('.map-claim', el => el.textContent);
  assert.match(explanation, /For a recurring reservation, the rule determines the spacing and number/);
  assert.doesNotMatch(explanation, /No conditions declared/);
  assert.match(await page.$eval('.map-claim [data-map-focus="source"]', el => el.textContent), /Room reservation/);
  assert.match(await page.$eval('.map-claim [data-map-focus="target"]', el => el.textContent), /Recurrence rule/);
  await page.click('.map-claim details summary');
  const evidence = '.map-claim details[open]';
  assert.match(await page.$eval(evidence, el => el.textContent), /RoomReservation.bookings recurrence/);
  const locator = evidence + ' .ca-evidence-source-toggle';
  assert.match(await page.$eval(locator, el => el.textContent), /room_calendar\.py · lines 34–38/);
  await page.click(locator);
  assert.match(await page.$eval(evidence + ' .ca-evidence-source-path:not([hidden])', el => el.textContent), /repo:fixture · room_calendar\.py/);
  await page.click('[data-map-focus="edge-target"]');
  await page.waitForFunction(() => document.querySelector('.map-inspector')?.textContent.includes('number of days between bookings'));
  assert.equal(await page.$eval('[data-map-focus="reading-step:concepts"]', el => el.getAttribute('aria-current')), 'step');
  await page.$eval(edges + '[aria-label*="builds upon Room ·"]', el => el.focus());
  await page.keyboard.press('Enter');
  await page.click('.map-claim details summary');
  assert.match(await page.$eval(evidence + ' a', el => el.href), /\/room_calendar\.py#L28-L35$/);
} finally {
  await browser.close();
}
