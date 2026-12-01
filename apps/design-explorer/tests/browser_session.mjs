// Puppeteer fixture for entering Explorer through its private file and querying
// the running fixture using the same authenticated transport as the reader.
import { pathToFileURL } from "node:url";

export async function openExplorer(page, launchFile) {
  await page.evaluateOnNewDocument(() => {
    window.fixtureFetch = async (path, options) => {
      const { sessionFetch } = await import("/assets/continuous-assurance/session.mjs");
      return sessionFetch(path, options);
    };
  });
  await page.goto(pathToFileURL(launchFile).href);
  await page.waitForFunction(() => location.protocol === "http:" && location.pathname === "/"
    && document.querySelector('#continuousAssuranceApp[aria-busy="false"]'));
}

export function fixtureResponse(page, path, options) {
  return page.evaluate(async (url, init) => {
    const response = await window.fixtureFetch(url, init);
    return { status: response.status, body: await response.json() };
  }, String(path), options);
}
