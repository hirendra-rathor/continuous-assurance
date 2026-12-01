// Unit tests for definition graph normalization, inspection, visibility, palettes, focus, and indexed search.
// Small synthetic definitions isolate browser projection rules from model parsing.
import assert from "node:assert/strict";
import test from "node:test";
import { normalizeGraph } from "../src/continuous_assurance_design_explorer/static/semantic-model/normalization.js";
import { areaPalette, visibleModel, focusSets, isSelectionVisible, selectedAreaId, selectedEdge, retainedSelection } from "../src/continuous_assurance_design_explorer/static/semantic-model/projection.js";
import { searchGraph } from "../src/continuous_assurance_design_explorer/static/semantic-model/model_search.js";
import { computeLayout, constrainAspect } from "../src/continuous_assurance_design_explorer/static/semantic-model/layout.js";
import { NODE_SIZE } from "../src/continuous_assurance_design_explorer/static/semantic-model/layout_primitives.js";

function graph() {
  return normalizeGraph({
    areas: [{ id: "area:one", label: "One", version: "1.0.0", definition: { competency_questions: [{ question: "Why is recovery required?" }] } },
      { id: "area:two", label: "Two" }],
    nodes: [
      { id: "one:facet:z", kind: "aspect-kind", area_id: "area:one", label: "Z first", order: 0,
        details: { fields: [{ name: "recovery", type: "object", fields: [{ name: "checkpoint", type: "references" }] }] } },
      { id: "one:facet", kind: "facet-kind", area_id: "area:one", label: "A second", order: 1 },
      { id: "area:one", kind: "semantic-area", area_id: "area:one", label: "Area", order: 2 },
      { id: "two:facet", kind: "facet-kind", area_id: "area:two", label: "Upstream", order: 3 },
    ],
    edges: [{ id: "dependency", area_id: "area:one", predicate: "definition:depends-on", source_id: "area:one", target_id: "two:facet" },
      { id: "incoming", area_id: "area:two", predicate: "predicate:incoming", source_id: "two:facet", target_id: "one:facet" }],
  });
}
const state = { activeAreas: new Set(["area:one"]) };

test("six semantic areas have distinct node and frame palettes", () => {
  const palettes = Array.from({ length: 6 }, (_, index) => areaPalette(index));
  const compactAreas = ['domain', 'architecture', 'subsystem-design', 'subsystem-interfaces', 'state-management', 'verification'];
  compactAreas.forEach((name, index) => {
    assert.deepEqual(areaPalette(0, `area:${name}`), palettes[index], 'A partial inventory keeps its area colors');
  });
  for (const channel of ["fill", "stroke", "frame"]) {
    assert.equal(new Set(palettes.map(palette => palette[channel])).size, palettes.length);
  }
});

test("additional areas use a stable neutral color without borrowing a maintained area's identity", () => {
  const neutral = areaPalette(2, 'area:additional');
  for (let index = 0; index < 6; index++) {
    assert.deepEqual(areaPalette(index, 'area:additional'), neutral);
    assert.notEqual(neutral.stroke, areaPalette(index).stroke);
  }
});

test("new kind identities retain ownership and authored order", () => {
  const data = graph();
  assert.deepEqual(data.nodes.map(n => n.id), ["one:facet:z", "one:facet", "area:one", "two:facet"]);
  assert.equal(data.nodes[0].area_id, "area:one");
  assert.equal(data.nodes[0].occurrences.length, 0);
});

test("active areas expose their definitions and only their outgoing context", () => {
  const model = visibleModel(graph(), state);
  assert.equal(model.nodes.length, 4);
  assert.deepEqual(model.edges.map(e => e.id), ["dependency"]);
  assert.deepEqual([...model.contextNodeIds], ["two:facet"]);
});

test("selection focuses adjacent definition links without changing area visibility", () => {
  const model = visibleModel(graph(), state);
  const focus = focusSets(model, { type: "node", id: "area:one" });
  assert.deepEqual([...focus.nodes], ["one:facet:z", "one:facet", "area:one", "two:facet"]);
  assert.equal(model.nodes.length, 4);
});

test("search finds nested field structures and area explanations", () => {
  const data = graph();
  assert.equal(searchGraph(data, "checkpoint references", new Set())[0].id, "one:facet:z");
  assert.equal(searchGraph(data, "recovery required", new Set())[0].id, "area:one");
});

test("search ranks a kind ID, authored name, or display label ahead of references", () => {
  const id = "architecture:architectural-participants:role-and-scope";
  const data = normalizeGraph({
    areas: [{ id: "area:architecture", label: "Architecture" }],
    nodes: [
      { id: "architecture:architectural-participants", kind: "facet-kind",
        area_id: "area:architecture", label: "Architectural participants",
        details: { aspects: [{ id, label: "Role and scope" }] } },
      { id, kind: "aspect-kind", area_id: "area:architecture", label: "Role and scope" },
    ],
    edges: [],
  });
  assert.equal(searchGraph(data, id, new Set())[0].id, id);
  assert.equal(searchGraph(data, "role-and-scope", new Set())[0].id, id);
  assert.equal(searchGraph(data, "Role and scope", new Set())[0].id, id);
});

test("search indexes graph content once while active-area ranking remains current", () => {
  const data = graph();
  let reads = 0;
  data.nodes[0].details = { toJSON() { reads += 1; return { checkpoint: "references" }; } };
  const first = searchGraph(data, "checkpoint", new Set())[0];
  const active = searchGraph(data, "checkpoint", new Set(["area:one"]))[0];
  assert.equal(active.id, first.id);
  assert.equal(active.score, first.score + 5);
  assert.equal(reads, 1);
  const replacement = graph();
  replacement.nodes[0].details = { field: "replacement" };
  assert.equal(searchGraph(replacement, "replacement", new Set())[0].id, "one:facet:z");
});

test("compact graph reconstructs area inspection from kind and predicate details", () => {
  const fields = [{ name: "checkpoint", type: "references" }];
  const data = normalizeGraph({
    kind: "semantic-area-definition-graph",
    areas: [{ id: "area:one", definition: { id: "area:one", label: "One" } }],
    nodes: [
      { id: "one:facet", kind: "facet-kind", area_id: "area:one", details: { id: "one:facet", aspects: [{ id: "one:facet:aspect" }] } },
      { id: "one:facet:aspect", kind: "aspect-kind", area_id: "area:one", details: { id: "one:facet:aspect", fields } },
    ],
    edges: [{ id: "predicate", source_id: "one:facet", target_id: "one:facet:aspect", area_id: "area:one", category: "predicate-definition", details: { id: "one:permits" } }],
  });
  assert.strictEqual(data.areas[0].definition.facet_kinds[0].aspects[0].fields, fields);
  assert.equal(data.areas[0].definition.predicates[0].id, "one:permits");
});

function containmentGraph() {
  return normalizeGraph({
    kind: "semantic-area-definition-graph",
    areas: [{ id: "area:one" }, { id: "area:two" }],
    nodes: [
      { id: "area:one", area_id: "area:one", kind: "semantic-area" },
      { id: "area:two", area_id: "area:two", kind: "semantic-area" },
      { id: "one:a", area_id: "area:one", kind: "facet-kind", details: { aspects: [{ id: "one:a:first" }, { id: "one:a:second" }] } },
      { id: "one:b", area_id: "area:one", kind: "facet-kind", details: { aspects: [{ id: "one:b:target" }] } },
      { id: "two:a", area_id: "area:two", kind: "facet-kind", details: { aspects: [{ id: "two:a:target" }] } },
      ...["one:a:first", "one:a:second", "one:b:target", "two:a:target"].map(id => ({ id, area_id: `area:${id.split(":")[0]}`, kind: "aspect-kind" })),
    ],
    edges: [
      { id: "owns", predicate: "definition:defines", source_id: "area:one", target_id: "one:a" },
      { id: "permits", predicate: "definition:permits", source_id: "one:a", target_id: "one:a:first" },
      { id: "facets", predicate: "requires", source_id: "one:a", target_id: "one:b" },
      { id: "cross", predicate: "maintains", source_id: "one:a", target_id: "two:a:target" },
      { id: "aspect-1", predicate: "motivates", source_id: "one:a:first", target_id: "one:b:target" },
      { id: "aspect-2", predicate: "motivates", source_id: "one:a:second", target_id: "one:b:target" },
      { id: "internal", predicate: "links", source_id: "one:a:first", target_id: "one:a:second" },
    ].map(edge => ({ ...edge, area_id: "area:one" })),
  });
}

test("containment uses frames and includes parents of related context kinds", () => {
  const model = visibleModel(containmentGraph(), state);
  assert.equal(model.edges.length, 5);
  assert.ok(model.nodes.some(node => node.id === "two:a"));
  assert.ok(model.nodes.some(node => node.id === "area:two"));
  assert.equal(model.aspectOwners.get("two:a:target"), "two:a");
});

test("context area selection focuses its visible containers and incident relationships", () => {
  const model = visibleModel(containmentGraph(), state);
  const selection = { type: "area", id: "area:two" };
  assert.equal(isSelectionVisible(model, selection), true);
  const focus = focusSets(model, selection);
  assert.ok(focus.hasFocus);
  assert.ok(focus.nodes.has("two:a"));
  assert.ok(focus.nodes.has("two:a:target"));
  assert.deepEqual([...focus.edges], ["cross"]);
  assert.deepEqual(focusSets(model, { type: "node", id: "area:two" }), focus);
  assert.equal(state.activeAreas.has("area:two"), false);
});

test("collapse derives directional summaries with recoverable original endpoints", () => {
  const data = containmentGraph();
  const model = visibleModel(data, { ...state, collapsedFacets: new Set(["one:a", "one:b"]) });
  const rollup = model.edges.find(edge => edge.derived && edge.predicate === "motivates");
  assert.deepEqual([rollup.source_id, rollup.target_id], ["one:a", "one:b"]);
  assert.deepEqual(rollup.original_edge_ids, ["aspect-1", "aspect-2"]);
  assert.equal(model.nodes.some(node => node.id === "one:a:first"), false);
  assert.equal(model.edges.find(edge => edge.id === "facets").derived, undefined);
  const internal = model.edges.find(edge => edge.derived && edge.predicate === "links");
  assert.equal(internal.source_id, internal.target_id);
  assert.deepEqual(internal.original_edge_ids, ["internal"]);
  assert.equal(visibleModel(data, state).edges.find(edge => edge.id === "aspect-1").source_id, "one:a:first");
  assert.ok(focusSets(model, { type: "edge", id: rollup.id }).nodes.has("one:b"));
});

test("layout contains children, separates siblings, and bounds drag positions", () => {
  const model = visibleModel(containmentGraph(), state);
  const { positions, sizes, regionSlots } = computeLayout(model);
  for (const node of model.nodes) {
    const parent = model.aspectOwners.get(node.id);
    if (!parent) continue;
    const point = positions.get(node.id), frame = { ...positions.get(parent), ...sizes.get(parent) };
    assert.ok(point.x > frame.x && point.y > frame.y);
    assert.ok(point.x + NODE_SIZE.width < frame.x + frame.width);
    assert.ok(point.y + NODE_SIZE.height < frame.y + frame.height);
    const clamped = constrainAspect({ x: -10000, y: 10000 }, frame);
    assert.ok(clamped.x > frame.x && clamped.y + NODE_SIZE.height < frame.y + frame.height);
  }
  const first = { ...positions.get("one:a"), ...sizes.get("one:a") };
  const second = positions.get("one:b");
  assert.ok(first.x + first.width < second.x || first.y + first.height < second.y);
  assert.deepEqual(positions.get("area:one"), { x: regionSlots.get("area:one").x, y: regionSlots.get("area:one").y });
});

test("collapse preserves inventory counts and only removes visible children", () => {
  const data = containmentGraph();
  const expanded = visibleModel(data, state);
  const collapsed = visibleModel(data, { ...state, collapsedFacets: new Set(["one:a", "one:b", "two:a"]) });
  assert.equal(collapsed.activeDefinitionCount, expanded.activeDefinitionCount);
  assert.deepEqual(collapsed.activeRegions.map(r => r.node_count), expanded.activeRegions.map(r => r.node_count));
  assert.ok(collapsed.nodes.length < expanded.nodes.length);
});

test("Aspect focus includes direct relationships and owner highlights without Facet relationships", () => {
  const model = visibleModel(containmentGraph(), state);
  const focus = focusSets(model, { type: "node", id: "one:a:first" });
  assert.deepEqual([...focus.edges].sort(), ["aspect-1", "internal"]);
  assert.ok(focus.nodes.has("one:a"));
  assert.ok(focus.nodes.has("one:b"));
  assert.equal(focus.nodes.has("two:a"), false);
  assert.ok(focusSets(model, { type: "node", id: "one:a" }).edges.has("facets"));
});

test("derived selections resolve their area and expire when hidden; authored selections remain inspectable", () => {
  const data = containmentGraph();
  const model = visibleModel(data, { ...state, collapsedFacets: new Set(["one:a"]) });
  const edge = model.edges.find(e => e.derived && e.predicate === "motivates");
  const selection = { type: "edge", id: edge.id };
  assert.equal(selectedEdge(data, model, selection), edge);
  assert.equal(selectedAreaId(data, selection, model), "area:one");
  assert.equal(retainedSelection(data, model, selection), selection);
  const hidden = visibleModel(data, { ...state, activeAreas: new Set() });
  assert.equal(retainedSelection(data, hidden, selection), null);
  const authored = { type: "edge", id: "aspect-1" };
  assert.equal(retainedSelection(data, hidden, authored), authored);
  assert.equal(selectedAreaId(data, authored, hidden), "area:one");
});

function externalModel() {
  const data = containmentGraph();
  data.nodes.push({ id: "missing", kind: "unresolved", area_id: "" });
  data.edges.push({ id: "external", source_id: "one:a:first", target_id: "missing", area_id: "area:one", predicate: "motivates" });
  return visibleModel(data, state);
}

test("external endpoint groups cannot become empty semantic-area selections", () => {
  const model = externalModel();
  assert.ok(model.activeRegions.some(r => r.external));
  const selection = { type: "area", id: "" };
  assert.equal(isSelectionVisible(model, selection), false);
  assert.equal(focusSets(model, selection).hasFocus, false);
});

test("external drag positions stay in their region and survive automatic layout", () => {
  const model = externalModel();
  const initial = computeLayout(model);
  const authored = initial.positions.get("missing");
  const frame = initial.regionSlots.get(model.nodeRegions.get("missing"));
  const moved = { x: authored.x + 20, y: authored.y };
  assert.deepEqual(computeLayout(model, new Map([["missing", moved]])).positions.get("missing"), moved);
  const clamped = computeLayout(model, new Map([["missing", { x: 4000, y: 4000 }]])).positions.get("missing");
  assert.ok(clamped.x >= frame.x && clamped.x + NODE_SIZE.width <= frame.x + frame.width);
  assert.ok(clamped.y >= frame.y && clamped.y + NODE_SIZE.height <= frame.y + frame.height);
});

test("invalid saved coordinates fall back to authored layout and missing frames reject drags", () => {
  const model = visibleModel(containmentGraph(), state);
  const authored = computeLayout(model).positions.get("one:a:first");
  for (const point of [null, { x: NaN, y: 0 }, { x: 0, y: Infinity }]) {
    assert.deepEqual(computeLayout(model, new Map([["one:a:first", point]])).positions.get("one:a:first"), authored);
  }
  assert.equal(constrainAspect({ x: 10, y: 10 }, {}), null);
  assert.equal(constrainAspect({ x: 10, y: 10 }, undefined), null);
});
