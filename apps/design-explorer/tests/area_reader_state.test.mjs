// Unit tests for Semantic Area reader URL selection, ownership, and recovery.
// Synthetic kinds isolate navigation rules; browser checks cover real definitions and DOM retention.
import assert from "node:assert/strict";
import test from "node:test";
import { readerLocation, readerSelection, sameAreaLocation } from "../src/continuous_assurance_design_explorer/static/shell/area-reader-state.js";

const definition = { facet_kinds: [
  { id: "area:z", aspects: [{ id: "area:z:first" }] },
  { id: "area:a", aspects: [{ id: "area:a:second" }] },
] };
const location = search => new URL(`https://design-explorer.test/semantic-areas/area:test/${search}`);

test("reader defaults to authored order and resolves a facet's own aspect", () => {
  assert.equal(readerSelection(definition, location("")).facet.id, "area:z");
  const selected = readerSelection(definition, location("?facet=area:a&aspect=area:a:second"));
  assert.equal(selected.facet.id, "area:a");
  assert.equal(selected.aspect.id, "area:a:second");
  assert.equal(selected.message, "");
});

test("missing kinds recover locally without treating another facet's aspect as selected", () => {
  for (const [query, facetId, diagnostic] of [
    ["?facet=missing", "area:z", /topic type is unavailable/],
    ["?facet=area:a&aspect=missing", "area:a", /does not belong/],
    ["?facet=area:a&aspect=area:z:first", "area:a", /does not belong/],
    ["?facet=missing&aspect=area:z:first", "area:z", /topic type is unavailable/],
  ]) {
    const selected = readerSelection(definition, location(query));
    assert.equal(selected.facet.id, facetId);
    assert.equal(selected.aspect, null);
    assert.match(selected.message, diagnostic);
  }
});

test("an aspect-only link finds its owning facet without overriding an explicit facet", () => {
  const selected = readerSelection(definition, location("?aspect=area:a:second"));
  assert.equal(selected.facet.id, "area:a");
  assert.equal(selected.aspect.id, "area:a:second");
  assert.equal(selected.message, "");
  assert.match(readerSelection(definition, location("?aspect=missing")).message, /does not belong/);
});

test("equivalent query spellings share a location while distinct selections remain different", () => {
  const literal = location("?facet=area:a&aspect=area:a:second");
  assert.equal(sameAreaLocation(literal, location("?aspect=area%3Aa%3Asecond&facet=area%3Aa")), true);
  for (const other of ["?facet=area:z", "?facet=area:a", "?facet=area:a&aspect=area:a:second&view=graphs"]) {
    assert.equal(sameAreaLocation(literal, location(other)), false);
  }
  assert.equal(literal.searchParams.get("facet"), "area:a");
});

test("unavailable and empty definitions have no reading selection", () => {
  for (const data of [null, { facet_kinds: [] }]) {
    assert.deepEqual(readerSelection(data, location("")), { facet: null, aspect: null, message: "" });
  }
});

test("reading locations remove graph state and encode identities without mutating the original URL", () => {
  const original = location("?view=graphs&graph=traceability&document=review.md&facet=old&aspect=old#section");
  const selected = readerLocation(original, "area:a", "area:a:space & punctuation");
  assert.equal(selected.pathname, original.pathname);
  assert.deepEqual([...selected.searchParams], [["facet", "area:a"], ["aspect", "area:a:space & punctuation"]]);
  assert.equal(selected.hash, "");
  assert.equal(original.searchParams.get("view"), "graphs");
  assert.equal(readerLocation(selected, "area:z").searchParams.has("aspect"), false);
});
