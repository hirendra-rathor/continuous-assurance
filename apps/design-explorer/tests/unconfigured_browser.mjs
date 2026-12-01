// Exercise Design Explorer's unconfigured-request view in Chrome against the real server.
// Wait for the error view before checking recovery actions and navigation.
import { openExplorer } from "./browser_session.mjs";
import assert from "node:assert/strict";
import { launch } from "puppeteer";

const [url, launchFile, executablePath] = process.argv.slice(2);
const browser = await launch({ executablePath, headless: true,
  args: ["--disable-background-networking"] });
try {
  const page = await browser.newPage();
  await openExplorer(page, launchFile);
  let navigations = 0;
  page.on("framenavigated", frame => {
    if (frame === page.mainFrame()) navigations += 1;
  });
  await page.goto(url);
  const failure = await page.waitForSelector('[data-view="request-failure"]');
  assert.equal(await failure.evaluate(node => node.dataset.errorCode), "snapshot-unavailable");
  const text = await failure.evaluate(node => node.textContent);
  assert(text.includes("explicit model directory"), text);
  assert(text.includes("--model-directory"), text);
  assert(text.includes("create or associate"), text);
  assert(text.includes("Retry request"));
  assert(text.includes("Open system overview"));
  // Observe the settled failure view for the same 500 ms window as the old
  // network-idle check. Cancelled module reads can stay in Puppeteer's counter.
  await new Promise(resolve => setTimeout(resolve, 500));
  assert.equal(page.url(), url);
  assert.equal(navigations, 1, "An unavailable snapshot must not trigger a reload loop");
} finally {
  await browser.close();
}
