// Qualify real incoming-claim controls, directed endpoints, and support disclosures.
// Python supplies a compiled six-area publication and an isolated screenshot path.
import { openExplorer } from "./browser_session.mjs";
import assert from "node:assert/strict";
import { launch } from "puppeteer";

const [url, launchFile, executablePath, screenshotPath] = process.argv.slice(2);
const browser = await launch({ executablePath, headless: true,
  args: ["--disable-background-networking"] });
try {
  const page = await browser.newPage();
  await openExplorer(page, launchFile);
  const errors = [];
  page.on("pageerror", error => errors.push(error.message));
  const view = name => page.waitForSelector(`#continuousAssuranceApp[data-view="${name}"][aria-busy="false"]`);
  const enter = selector => Promise.all([page.waitForNavigation(), page.click(selector)]);
  const openQuestion = async (focusId, lensId) => {
    const direct = new URL('/continuous-assurance/connected-model/', url);
    direct.search = new URLSearchParams({ snapshot_id: new URL(url).searchParams.get('snapshot_id'),
      focus_id: focusId, lens_id: lensId });
    await page.goto(direct.href);
    await view('connected-model');
  };
  await page.setViewport({ width: 1280, height: 1000 });
  await page.goto(url);
  await view("facet-connection");
  const incoming = 'nav[aria-label="Connection categories"] a[href*="category=claims"][href*="direction=incoming"]';
  const outgoing = 'nav[aria-label="Connection categories"] a[href*="category=claims"][href*="direction=outgoing"]';
  assert.equal(await page.$eval(incoming, node => node.textContent), "Incoming claims");
  assert.equal(await page.$eval(outgoing, node => node.textContent), "Outgoing claims");
  await enter(incoming);
  await view("facet-connection");
  assert.equal(await page.$eval(incoming, node => node.getAttribute("aria-current")), "page");
  assert.equal(await page.$$eval('.ca-relationship-list > [data-category="relationship-claim"]', nodes => nodes.filter(n => n.querySelector('[title="subsystem-interfaces:binds-provider"]')).length), 2);
  assert.equal(await page.$('[data-category="content-reference"]'), null);
  // The target selection does not reverse the stored arrows or endpoint links.
  const ends = await page.$$eval('[data-category="relationship-claim"] .ca-reading-connection a', nodes => nodes.filter(n => n.closest('article').querySelector('[title="subsystem-interfaces:binds-provider"]')).map(n => n.title));
  assert.equal(ends.length, 4);
  for (let index = 0; index < ends.length; index += 2) {
    assert.equal(ends[index], "perspective:subsystem-interfaces:interfaces/example:interface-definition");
    assert.equal(ends[index + 1], "perspective:architecture:architectural-participants/example:role-and-scope");
  }
  await enter(outgoing);
  await view("facet-connection");
  assert(await page.$$eval('[data-category="relationship-claim"] .ca-reading-connection a:first-child', nodes => nodes.every(n => n.title === "perspective:architecture:architectural-participants/example:role-and-scope")));
  assert.equal(await page.$eval(outgoing, node => node.getAttribute("aria-current")), "page");

  await enter(incoming);
  await view("facet-connection");
  const query = new URL(page.url());
  // Page size has no control; set only that bound before using Facet summaries.
  query.searchParams.set("support_limit", "1");
  await page.goto(query.href);
  await view("facet-connection");
  await enter('nav[aria-label="Connection detail"] a[href*="aggregate=true"]');
  await view("facet-connection");
  const summary = new URL(page.url());
  assert.equal(summary.searchParams.get("aggregate"), "true");
  assert.equal(summary.searchParams.get("direction"), "incoming");
  assert.equal(summary.searchParams.get("category"), "claims");
  // The support budget spans all groups; reach the provider group before
  // asserting its independent support continuation.
  while (!await page.$$eval('[data-category="derived"] [data-category="relationship-claim"]',
    nodes => nodes.some(n => n.querySelector('[title="subsystem-interfaces:binds-provider"]')))) {
    const count = await page.$$eval('[data-category="relationship-claim"]', nodes => nodes.length);
    await page.click('.ca-connected-reading > button');
    await page.waitForFunction(before => document.querySelectorAll('[data-category="relationship-claim"]').length > before, {}, count);
  }
  assert.equal(await page.$$eval('[data-category="derived"] [data-category="relationship-claim"]', nodes => nodes.filter(n => n.querySelector('[title="subsystem-interfaces:binds-provider"]')).length), 1);
  await page.click('.ca-connected-reading > button');
  await page.waitForFunction(() => [...document.querySelectorAll('[data-category="derived"] [data-category="relationship-claim"]')].filter(n => n.querySelector('[title="subsystem-interfaces:binds-provider"]')).length === 2);
  const contents = await page.$$eval('[data-category="derived"]', nodes => nodes.map(n => n.textContent).join("\n"));
  assert(contents.includes("The request handler provides submission within the inspected desk instance."));
  assert(contents.includes("The provider delegates retention to the request book; delivery remains unestablished."));
  assert(contents.includes("RequestBook construction and put") && contents.includes("Adapter.post"));
  assert(contents.includes("adds no separate relationship between the topics"));
  await page.$$eval('.ca-connection-supports, .ca-relationship-card .ca-source-disclosure', nodes => nodes.forEach(n => { n.open = true; }));
  await page.screenshot({ path: screenshotPath, fullPage: true });
  await page.$$eval('[data-category="relationship-claim"]', nodes => nodes.find(n => n.querySelector('[title="subsystem-interfaces:binds-provider"]')).querySelector('a').dataset.providerLink = 'true');
  await enter('[data-provider-link]');
  await view("facet");
  assert(new URL(page.url()).searchParams.get("facet_id").startsWith("perspective:subsystem-interfaces:"));
  assert.match(new URL(page.url()).hash, /^#line-\d+$/);
  assert(await page.$(new URL(page.url()).hash));

  // An inspected test targets a domain rule across Perspectives.
  query.pathname = "/continuous-assurance/facet-connection/";
  query.searchParams.delete("direction"); query.searchParams.delete("category");
  query.searchParams.delete("support_limit"); query.searchParams.set("aggregate", "false");
  query.searchParams.set("focus_id", "perspective:domain:domain-rules/example:rule-definition");
  await page.goto(query.href);
  await view("facet-connection");
  await openQuestion(query.searchParams.get('focus_id'), 'what-verifies-this');
  assert.equal(await page.$eval('.ca-reading-header h1', node => node.textContent), "What tests target this?");
  const links = await page.$$eval('[data-category="relationship-claim"] .ca-reading-connection a', nodes => nodes.map(n => ({ id: n.title, href: n.href })));
  assert.equal(links[0].id, "perspective:verification:tests/example:verification-approach");
  assert.match(new URL(links[0].href).hash, /^#line-\d+$/);
  assert.equal(links[1].id, query.searchParams.get("focus_id"));
  assert.match(new URL(links[1].href).hash, /^#line-\d+$/);
  await enter('[data-category="relationship-claim"] .ca-reading-connection a');
  await view("facet");
  assert.equal(new URL(page.url()).searchParams.get("facet_id"), "perspective:verification:tests/example");
  query.searchParams.set("focus_id", "perspective:domain:required-capabilities/example:capability-description");
  await page.goto(query.href);
  await view("facet-connection");
  await openQuestion(query.searchParams.get('focus_id'), 'how-is-this-realized');
  assert.equal(await page.$eval('.ca-reading-header h1', node => node.textContent), "How is this realized?");
  assert((await page.$eval('.ca-relationship-list', node => node.textContent)).includes("contributes to"));
  assert.deepEqual(errors, []);
} finally {
  await browser.close();
}
