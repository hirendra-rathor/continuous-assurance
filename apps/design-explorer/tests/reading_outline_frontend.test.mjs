// Unit-test captured-heading hierarchy and depth limits without importing DOM views.
import assert from "node:assert/strict";
import test from "node:test";
import { outlineSections } from "../src/continuous_assurance_design_explorer/static/continuous-assurance/reading-outline.mjs";

const heading = (level, label) => ({ level, label, anchor: label });
const labels = sections => sections.map(section => [section.label, section.children.map(child => child.label)]);

test("parent numbering is independent of children and deeper sections stay out of the rail", () => {
  const outline = [
    heading(1, "Facet"), heading(2, "Message structure"),
    ...["messages", "information-groups", "interpretation-rules", "qualifications", "Evidence"].map(label => heading(3, label)),
    heading(2, "Identity and correlation"), heading(3, "identifiers"),
    heading(4, "Hidden detail"), heading(5, "Deeper detail"), heading(6, "Deepest detail"),
    heading(3, "correlation-rules"), heading(2, "Sequencing"),
  ];
  const before = structuredClone(outline);
  const sections = outlineSections(outline, "Facet");
  assert.deepEqual(labels(sections), [
    ["Message structure", ["messages", "information-groups", "interpretation-rules", "qualifications", "Evidence"]],
    ["Identity and correlation", ["identifiers", "correlation-rules"]], ["Sequencing", []],
  ]);
  assert.deepEqual(sections[0].children, outline.slice(2, 7));
  assert.deepEqual(outline, before);
});

test("leading subsections remain roots until an authored parent appears", () => {
  const outline = [heading(1, "Title"), heading(3, "Scope"), heading(3, "Terms"),
    heading(2, "Design"), heading(3, "Details")];
  assert.deepEqual(labels(outlineSections(outline, "Title")), [
    ["Scope", []], ["Terms", []], ["Design", ["Details"]],
  ]);
});

test("H1 parts retain their groups and only the displayed title is omitted", () => {
  const outline = [heading(1, "Part I"), heading(2, "Intro"),
    heading(1, "Part II"), heading(2, "Appendix"), heading(3, "Appendix detail")];
  assert.deepEqual(labels(outlineSections(outline)), [
    ["Part I", ["Intro"]], ["Part II", ["Appendix"]],
  ]);
  assert.deepEqual(labels(outlineSections(outline, "Part I")), [
    ["Intro", []], ["Part II", ["Appendix"]],
  ]);
});

test("a skipped heading rank does not invent an intermediate parent", () => {
  assert.deepEqual(labels(outlineSections([heading(2, "Parent"), heading(4, "Child"),
    heading(5, "Grandchild"), heading(2, "Next")])), [
    ["Parent", ["Child"]], ["Next", []],
  ]);
});

test("empty outlines and title-only documents stay empty", () => {
  assert.deepEqual(outlineSections([]), []);
  assert.deepEqual(outlineSections([heading(1, "Title")], "Title"), []);
  assert.deepEqual(labels(outlineSections([heading(1, "Title")])), [["Title", []]]);
});
