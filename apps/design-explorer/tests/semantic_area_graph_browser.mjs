// Browser integration for one configured area's definition and explanation graph.
// The Python smoke test supplies an isolated server and a separate render budget
// for every area. Real Mermaid output must remain visible after desktop/mobile resize.
import { openExplorer } from "./browser_session.mjs";
import assert from "node:assert/strict";
import { launch } from "puppeteer";

const [baseUrl, launchFile, executablePath, areaId, screenshot] = process.argv.slice(2);
const browser = await launch({ executablePath, headless: true,
  args: ["--disable-background-networking"] });
try {
  const page = await browser.newPage();
  await openExplorer(page, launchFile);
  const errors = [];
  page.on("pageerror", error => errors.push(String(error)));
  await page.setViewport({ width: 1600, height: 1000 });
  await page.goto(`${baseUrl}/semantic-areas/`);
  const link = `[data-area-id="${areaId}"] h3 a`;
  await page.waitForSelector(link);
  const title = await page.$eval(link, node => node.textContent);
  await Promise.all([page.waitForNavigation(), page.click(link)]);
  await page.waitForSelector("#areaDefinition .definition-content");
  assert.equal(await page.$eval("#areaTitle", node => node.textContent.replace(/ definitions$/, "")), title);
  assert.match(await page.$eval("#areaDefinition", node => node.textContent), /Competency questions/);
  await page.click("#areaGraphsTab");
  await page.waitForSelector("#areaGraphCanvas svg .node", { timeout: 90000 });
  assert.equal(await page.$eval("#areaGraphTitle", node => node.textContent), "Artifact topology");
  let desktopWidth;
  for (const width of [1600, 390]) {
    await page.setViewport({ width, height: 1000 });
    await page.$eval("#areaGraphCanvas", node => node.scrollIntoView({ block: "center" }));
    // Allow resize observers and the following paint to finish before measuring.
    await page.evaluate(() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve))));
    await page.waitForFunction(() => {
      const svg = document.querySelector("#areaGraphCanvas svg");
      if (!svg) return false;
      const rect = svg.getBoundingClientRect();
      const canvas = svg.parentElement.getBoundingClientRect();
      const style = getComputedStyle(svg);
      return style.visibility === "visible" && style.display !== "none"
        && rect.width > 0 && rect.height > 0
        && rect.left >= 0 && rect.right <= window.innerWidth
        && rect.top >= 0 && rect.bottom <= window.innerHeight
        && rect.left >= canvas.left && rect.right <= canvas.right
        && rect.top >= canvas.top && rect.bottom <= canvas.bottom;
    });
    const renderedWidth = await page.$eval("#areaGraphCanvas svg", node => node.getBoundingClientRect().width);
    if (width === 1600) desktopWidth = renderedWidth;
    else assert.ok(renderedWidth < desktopWidth, "The graph must resize to the phone viewport");
    assert.equal(await page.evaluate(() => document.documentElement.scrollWidth > window.innerWidth), false);
    if (screenshot) await page.screenshot({ path: screenshot.replace(/\.png$/, `-${width}.png`) });
  }
  assert.deepEqual(errors, []);
} finally {
  await browser.close();
}
