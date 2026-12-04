// Unit checks for Explorer routing, workspace identity, appearance preferences,
// tab titles, snapshot state, and evidence filenames. Browser suites own rendered
// navigation, theme contrast, and disclosure behavior.

import assert from "node:assert/strict";
import test from "node:test";
import { readFileSync } from "node:fs";
import { runInNewContext } from "node:vm";
import {
  ContinuousAssuranceApiError,
  apiHrefForLocation,
  apiHrefForRoute,
  assertLocalApiHref,
  routeForLocation,
  payloadMatchesRoute,
} from "../src/continuous_assurance_design_explorer/static/continuous-assurance/routing.mjs";
import { groupPerspectives, singleSystemLabel, modelTitle, overviewHref, hasSystemMap, sourceStatusLabel, updateRecommendation } from "../src/continuous_assurance_design_explorer/static/continuous-assurance/workspace.mjs";
import { sourceLabel } from "../src/continuous_assurance_design_explorer/static/continuous-assurance/views/evidence.mjs";

test("evidence filenames distinguish directories and omit repository identifiers", () => {
  const sources = [
    { repository: "repo:a", path: "src/queue.py" },
    { repository: "repo:a", path: "src/worker/config.py" },
    { repository: "repo:a", path: "src/api/config.py" },
    { repository: "repo:a", path: "src/shared.py" },
    { repository: "repo:b", path: "src/shared.py" },
  ];
  assert.deepEqual(sources.map(source => sourceLabel(source, sources)),
    ["queue.py", "worker/config.py", "api/config.py", "shared.py", "shared.py"]);
  assert.equal(sourceLabel(sources[0], [sources[0], sources[0]]), "queue.py");
});


import { descriptionSummary } from "../src/continuous_assurance_design_explorer/static/shell/icons.js";

test("card summaries retain abbreviations and normalize authored line breaks", () => {
  const cases = [
    ["  ", ""],
    ["No punctuation", "No punctuation"],
    ["Inputs, e.g. messages, are modeled. More detail follows.", "Inputs, e.g. messages, are modeled."],
    ["Use i.e. precise labels. Another sentence.", "Use i.e. precise labels."],
    ["Ask why? Then answer!", "Ask why?"],
    ["A definition spans\nmultiple lines. Further detail.", "A definition spans multiple lines."],
  ];
  for (const [description, summary] of cases) assert.equal(descriptionSummary(description), summary);
});

const ORIGIN = "http://127.0.0.1:1083";

test("model headings and navigation group by captured system identity", () => {
  const perspectives = [
    { id: "opaque:one", label: "Architecture", system: { id: "system:a", label: "Queue service" } },
    { id: "opaque:two", label: "Verification", system: { id: "system:a", label: "Queue service" } },
    { id: "opaque:three", label: "Architecture", system: { id: "system:b", label: "Queue service" } },
  ];
  assert.equal(modelTitle(perspectives.slice(0, 2)), "Queue service");
  assert.equal(singleSystemLabel(perspectives.slice(0, 2)), "Queue service");
  assert.equal(modelTitle(perspectives), "System overview");
  assert.equal(singleSystemLabel(perspectives), null, "Equal labels do not merge different systems");
  assert.equal(modelTitle([]), "System overview");
  assert.equal(singleSystemLabel([]), null);
  assert.deepEqual(groupPerspectives(perspectives).map(group => [group.id, group.perspectives.map(p => p.id)]), [
    ["system:a", ["opaque:one", "opaque:two"]], ["system:b", ["opaque:three"]],
  ]);
});

const titleCases = [
  ["identity arrives before the view", [["showWorkspaceName", "Acme"], ["setDocumentTitle", "Architecture"]],
    "Acme · Architecture · Design Explorer"],
  ["identity arrives after the view", [["setDocumentTitle", "Architecture"], ["showWorkspaceName", "Acme"]],
    "Acme · Architecture · Design Explorer"],
  ["the system replaces the checkout", [["showWorkspaceName", "acme-repo"], ["setDocumentTitle", "Architecture"], ["showWorkspaceName", "Acme"]],
    "Acme · Architecture · Design Explorer"],
  ["the view matches the system name", [["showWorkspaceName", "Acme"], ["setDocumentTitle", "Acme"]],
    "Acme · Acme · Design Explorer"],
  ["the view begins with the system name", [["showWorkspaceName", "Acme"], ["setDocumentTitle", "Acme · API"]],
    "Acme · Acme · API · Design Explorer"],
  ["the overview replaces a detail view", [["showWorkspaceName", "Acme"], ["setDocumentTitle", "Architecture"], ["setDocumentTitle", "System overview"]],
    "Acme · System overview · Design Explorer"],
];

for (const [index, [scenario, steps, expected]] of titleCases.entries()) {
  test(`tab titles preserve identity and view when ${scenario}`, async t => {
    const previousDocument = globalThis.document;
    const context = { textContent: "", hidden: true };
    globalThis.document = {
      title: "Design Explorer",
      getElementById: id => id === "designExplorerWorkspace" ? context : null,
    };
    t.after(() => {
      if (previousDocument === undefined) delete globalThis.document;
      else globalThis.document = previousDocument;
    });
    const shell = await import(`../src/continuous_assurance_design_explorer/static/shell/shell.js?title-case=${index}`);
    for (const [operation, value] of steps) shell[operation](value);
    assert.equal(context.textContent, "Acme");
    assert.equal(context.hidden, true, "Workspace identity is retained for tab titles without repeating it in the header");
    assert.equal(document.title, expected);
  });
}

test("the system route accepts shared snapshot status", () => {
  const route = routeForLocation({ pathname: "/continuous-assurance/", search: "" });
  assert.equal(payloadMatchesRoute(route, { kind: "continuous-assurance-snapshot-status" }), true);
  for (const kind of ["continuous-assurance-system-catalog", "continuous-assurance-system-failure"]) {
    assert.equal(payloadMatchesRoute(route, { kind }), false);
  }
  assert.equal(routeForLocation({ pathname: "/continuous-assurance/model-item/" }), null);
});

test("reader routes retain snapshot selection and reject a different page shape", () => {
  for (const view of ["perspective", "facet", "source-document", "diagram"]) {
    const selector = view.replaceAll("-", "_") + "_id";
    const location = { pathname: `/continuous-assurance/${view}/`, search: `?snapshot_id=captured&${selector}=selected&path=private` };
    const route = routeForLocation(location);
    assert.equal(apiHrefForLocation(location), `/api/design-explorer/continuous-assurance/${view}?snapshot_id=captured&${selector}=selected`);
    assert(payloadMatchesRoute(route, { kind: "continuous-assurance-reading", view }));
    assert.equal(payloadMatchesRoute(route, { kind: "continuous-assurance-reading", view: "wrong" }), false);
  }
});


test("connected routes carry focus, bounds and continuation without document selectors", () => {
  for (const view of ["connected-model", "facet-connection"]) {
    const location = { pathname: `/continuous-assurance/${view}/`, search: "?snapshot_id=captured&focus_id=system%3Aarea&aggregate=true&limit=1&support_limit=2&cursor=next&path=private&focus_kind=facet&source_facet_id=old&target_facet_id=old" };
    const route = routeForLocation(location);
    const query = new URL(apiHrefForLocation(location), ORIGIN).searchParams;
    assert.equal(query.get("focus_id"), "system:area");
    assert.equal(query.get("aggregate"), "true");
    assert.equal(query.get("limit"), "1");
    assert.equal(query.get("support_limit"), "2");
    assert.equal(query.get("cursor"), "next");
    assert.equal(query.has("path"), false);
    for (const retired of ["focus_kind", "source_facet_id", "target_facet_id"]) assert.equal(query.has(retired), false);
    assert(payloadMatchesRoute(route, { kind: "continuous-assurance-reading", view }));
    assert.equal(payloadMatchesRoute(route, { kind: "continuous-assurance-reading", view: "facet" }), false);
    assert.equal(payloadMatchesRoute(route, { kind: `continuous-assurance-${view}` }), false);
  }
});

test("server API links remain on the local Continuous Assurance surface", () => {
  assert.equal(
    assertLocalApiHref(
      "/api/design-explorer/continuous-assurance/perspective"
        + "?snapshot_id=snapshot-1&perspective_id=perspective-1",
      ORIGIN,
    ).href,
    ORIGIN + "/api/design-explorer/continuous-assurance/perspective"
      + "?snapshot_id=snapshot-1&perspective_id=perspective-1",
  );
  assert.throws(
    () => assertLocalApiHref(
      "https://example.test/api/design-explorer/continuous-assurance/system",
      ORIGIN,
    ),
    ContinuousAssuranceApiError,
  );
});




test("map actions require a snapshot with a prepared reader", () => {
  assert.equal(hasSystemMap({ snapshot_id: "capture", reading: [] }), true);
  assert.equal(hasSystemMap({ snapshot_id: "capture", view: "facet" }), true);
  assert.equal(hasSystemMap({ snapshot_id: "capture" }), false);
  assert.equal(hasSystemMap({ reading: [] }), false);
});

test("root overview has no publication selectors", () => {
  const location = { pathname: "/", search: "?repository_id=retired&branch=main" };
  assert.equal(routeForLocation(location).id, "system");
  assert.equal(apiHrefForRoute(location, routeForLocation(location)), "/api/design-explorer/continuous-assurance/system");
  assert.equal(overviewHref(), "/");
});

test("checkout status distinguishes commit history from uncommitted local files", () => {
  for (const [state, description] of [["equal", "at the same commit"], ["ahead", "1 commit ahead"],
    ["behind", "2 commits behind"], ["diverged", "1 commit ahead and 2 commits behind"], ["unknown", "comparison unavailable"]]) {
    const text = sourceStatusLabel({ branch: "main", working_tree: "modified", state, ahead: 1, behind: 2 });
    assert.ok(text.includes(description) && text.includes("uncommitted changes"));
  }
  assert.match(sourceStatusLabel({ branch: "detached HEAD", state: "equal", working_tree: "clean" }), /detached.*no uncommitted changes/);
  assert.match(sourceStatusLabel(null), /unavailable/);
});

test("only an unavailable Git comparison includes its recorded reason", () => {
  const status = { branch: "main", working_tree: "clean", state: "unknown" };
  const fallback = "On main, commit comparison unavailable, with no uncommitted changes.";
  assert.equal(sourceStatusLabel(status), fallback);
  for (const reason of ["The recorded commit is missing from local history.", "The graph has no recorded source commit."]) {
    assert.equal(sourceStatusLabel({ ...status, reason }), `${fallback} ${reason}`);
    assert.equal(sourceStatusLabel({ ...status, state: "equal", reason }), "On main at the same commit, with no uncommitted changes.");
  }
});

test("update advice distinguishes readable but unconfirmed checks from failed preparation", () => {
  const ready = { loading: "complete", compilation: "complete", validation: { outcome: "pass", coverage: "complete" },
    qualification: { preparation: { diagnostics: [] } } };
  assert.equal(updateRecommendation(ready), null);
  const inspection = { ...ready, qualification: null, validation: { outcome: 'incomplete', coverage: 'partial' } };
  assert.match(updateRecommendation({ ...inspection, reported_validation: { outcome: 'pass', coverage: 'complete' } }), /records a passing result, but Explorer could not verify it/);
  assert.match(updateRecommendation(inspection), /checks are incomplete/);
  assert.match(updateRecommendation({ ...inspection, reported_validation: { outcome: 'pass' }, validation: { outcome: 'fail', coverage: 'partial' } }), /checks reported problems/);
  assert.match(updateRecommendation({ ...ready, validation: { outcome: "incomplete", coverage: "partial" } }), /checks are incomplete/);
  assert.match(updateRecommendation({ ...ready, validation: { outcome: "fail", coverage: "complete" } }), /checks reported problems/);
  assert.match(updateRecommendation({ ...ready, qualification: { preparation: { diagnostics: [
    { code: "design-explorer.qualification-stale" },
  ] } } }), /could not confirm that the recorded checks still apply/);
  for (const unavailable of [{ loading: 'failed' }, { loading: 'partial' }, { compilation: 'partial' }, { compilation: 'unavailable' }]) {
    const reason = updateRecommendation({ ...ready, ...unavailable, qualification: null });
    assert.match(reason, /could not be fully opened/);
    assert.doesNotMatch(reason, /opened successfully/);
  }
});

test("appearance initializes before page mounting and still switches when storage is unavailable", () => {
  const script = readFileSync(new URL('../src/continuous_assurance_design_explorer/static/shell/appearance.js', import.meta.url), 'utf8');
  for (const [saved, expected, blocked] of [[null, 'dark', false], ['light', 'light', false], ['invalid', 'dark', false], [null, 'dark', true]]) {
    const root = { dataset: {}, style: {} };
    const handlers = {};
    const button = { addEventListener: (name, fn) => { handlers[name] = fn; }, setAttribute: (name, value) => { button[name] = value; } };
    let stored;
    runInNewContext(script, {
      document: { documentElement: root, getElementById: () => button,
        addEventListener: (name, fn) => { handlers[name] = fn; } },
      window: { addEventListener: (name, fn) => { handlers[name] = fn; } },
      localStorage: { getItem() { if (blocked) throw Error('denied'); return saved; },
        setItem(key, value) { if (blocked) throw Error('full'); stored = [key, value]; } },
    });
    assert.equal(root.dataset.appearance, expected);
    assert.equal(root.style.colorScheme, expected);
    handlers.DOMContentLoaded();
    handlers.click();
    const next = expected === 'dark' ? 'light' : 'dark';
    assert.equal(root.dataset.appearance, next);
    assert.equal(button['aria-label'], `Switch to ${expected} theme`);
    if (!blocked) assert.deepEqual(stored, ['design-explorer.appearance', next]);
    handlers.storage({ key: 'unrelated', newValue: expected });
    assert.equal(root.dataset.appearance, next);
    handlers.storage({ key: 'design-explorer.appearance', newValue: expected });
    assert.equal(root.dataset.appearance, expected);
  }
});
