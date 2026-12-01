// Qualify the default compact package label and catalog-to-reader navigation
// in Chrome against the real Design Explorer server and maintained definitions.
import { openExplorer } from "./browser_session.mjs";
import assert from "node:assert/strict";
import { launch } from "puppeteer";

const [baseUrl, launchFile, executablePath, screenshot, revision] = process.argv.slice(2);
const browser = await launch({ executablePath, headless: true,
  args: ["--disable-background-networking"] });
try {
  const page = await browser.newPage();
  await openExplorer(page, launchFile);
  await page.setViewport({ width: 1500, height: 1000 });
  await page.goto(`${baseUrl}/semantic-areas/`);
  await page.waitForSelector('.area-card[data-area-id="area:architecture"]');
  assert.equal(await page.$eval("#areaCatalogStatus", node => node.textContent),
    `compact modeler · revision ${revision}`);
  assert.equal(await page.$$eval(".area-card", nodes => nodes.length), 6);
  await page.screenshot({ path: screenshot.replace(".png", "-catalog.png"), fullPage: true });
  await Promise.all([page.waitForNavigation(), page.click('[data-area-id="area:architecture"] h3 a')]);
  await page.waitForFunction(() => document.querySelector("#areaTitle")?.textContent === "Architecture definitions");
  await page.waitForFunction(() => document.querySelector("#areaDefinition")?.textContent.includes("Competency questions"));
  assert.equal(new URL(page.url()).pathname, "/semantic-areas/area:architecture/");
  await page.waitForSelector('.area-reader-aspect h3');
  assert.equal(await page.$eval('.area-reader-aspect h3', node => node.textContent),
    'System boundary and context');
  assert.deepEqual(await page.$$eval('.area-reader-aspect .definition-fields > li > details > summary > strong',
    nodes => nodes.map(node => node.textContent)), ['System boundary', 'External context', 'References', 'Qualifications']);
  assert.equal(await page.$eval('.area-reader-aspect', node => node.dataset.aspectId),
    'architecture:system-context:system-boundary-and-context');
  await page.screenshot({ path: screenshot, fullPage: true });
} finally {
  await browser.close();
}
