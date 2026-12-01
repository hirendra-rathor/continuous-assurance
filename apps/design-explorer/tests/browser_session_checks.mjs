// Chrome integration for private launch, model reload, refresh, deep links and new tabs.
// Ticket replay and isolation use fixture data and the real HTTP session boundary.
import assert from "node:assert/strict";
import { pathToFileURL } from "node:url";
import { launch } from "puppeteer";
import { openExplorer } from "./browser_session.mjs";

const [origin, launchFile, executablePath, userDataDir] = process.argv.slice(2);
const browser = await launch({ executablePath, userDataDir, headless: true });
try {
  const page = await browser.newPage();
  await openExplorer(page, launchFile);
  await page.waitForFunction(() => document.querySelector("#designExplorerWorkspace")?.title);
  assert.equal(page.url(), origin + "/");
  assert.equal(await page.evaluate(() => document.referrer), "");
  await assert.rejects(
    page.evaluate(() => window.fixtureFetch("https://example.invalid/api/fixture")),
    /Select an API on this Design Explorer origin/,
  );
  const reload = await page.evaluate(async () => {
    const response = await window.fixtureFetch("/api/design-explorer/reload", {
      method: "POST", headers: { "Content-Type": "application/json" }, body: "{}",
    });
    return { status: response.status, body: await response.json() };
  });
  assert.equal(reload.status, 200);
  assert.equal(reload.body.reload.state, "idle");
  const deepLink = origin + "/semantic-areas/area:domain/#article-section";
  await page.goto(deepLink);
  await page.waitForSelector(".area-reader-article-header");
  await page.reload();
  await page.waitForSelector(".area-reader-article-header");
  assert.equal(page.url(), deepLink);
  const selector = ".area-reader-article-header .area-reader-explorer a";
  const destination = await page.$eval(selector, link => link.href);
  const opened = browser.waitForTarget(target => target.url() === destination);
  await page.click(selector);
  const tab = await (await opened).page();
  await tab.waitForFunction(node => document.querySelector("#inspector")?.textContent.includes(node),
    {}, new URL(destination).searchParams.get("node"));
  assert.equal(await tab.evaluate(() => window.opener), null);
  const history = await (await page.createCDPSession()).send("Page.getNavigationHistory");
  assert.ok(history.entries.every(entry => !entry.url.includes("/launch#")));

  const isolated = await browser.createBrowserContext();
  const outsider = await isolated.newPage();
  await outsider.goto(deepLink);
  await outsider.waitForFunction(() => location.pathname === "/launch");
  const refused = outsider.waitForResponse(response =>
    response.url() === origin + "/api/design-explorer/session" && response.status() === 401);
  await outsider.goto(pathToFileURL(launchFile).href);
  await refused;
  await outsider.waitForFunction(() => location.pathname === "/launch" && !location.hash);
  assert.match(await outsider.$eval("main", node => node.textContent), /Ctrl\+C.*ca browse/s);
  assert.equal(outsider.url(), origin + "/launch");

  await outsider.setRequestInterception(true);
  outsider.on("request", request => {
    if (new URL(request.url()).pathname === "/api/design-explorer/session") {
      request.respond({ status: 403, contentType: "application/json", body: "{}" });
    } else {
      request.continue();
    }
  });
  await outsider.goto(pathToFileURL(launchFile).href);
  await outsider.waitForFunction(() =>
    document.getElementById("launch-status")?.textContent.includes("origin check failed"));
  assert.ok(!await outsider.$eval("#launch-status", node => node.textContent.includes("expired")));

} finally {
  await browser.close();
}
