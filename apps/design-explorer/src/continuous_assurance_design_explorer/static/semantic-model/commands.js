import { graphBounds } from "./graph_geometry.js";
import { selectedAreaId } from "./model.js";
import { hideSearch } from "./search.js";
import { els, state } from "./state.js";
import { applyViewBox, fitBoundsToViewport } from "./viewport.js";

export function installCommandEvents({ renderAll }) {
  els.selectedButton.addEventListener("click", () => {
    activateSelectedOnly(renderAll);
  });
  els.allAreasButton.addEventListener("click", () => {
    activateAllAreas(renderAll);
  });
  els.resetButton.addEventListener("click", () => {
    resetExplorer(renderAll);
  });
  els.clearFocusButton.addEventListener("click", () => {
    clearFocus(renderAll);
  });
  els.fitButton.addEventListener("click", fitGraph);
  els.relayoutButton.addEventListener("click", () => {
    relayoutGraph(renderAll);
  });
  for (const [button, collapse] of [[els.collapseFacetsButton, true], [els.expandFacetsButton, false]]) {
    button.addEventListener("click", () => {
      for (const node of state.currentModel.nodes) {
        if (node.kind !== "facet-kind") continue;
        if (collapse) state.collapsedFacets.add(node.id);
        else state.collapsedFacets.delete(node.id);
      }
      state.selected = null;
      renderAll({ fit: true, relayout: true });
    });
  }
}

export function updateCommands(model) {
  const facets = model.nodes.filter(node => node.kind === "facet-kind");
  els.collapseFacetsButton.disabled = !facets.some(node => !state.collapsedFacets.has(node.id));
  els.expandFacetsButton.disabled = !facets.some(node => state.collapsedFacets.has(node.id));
  const areaId = selectedAreaId(state.graph, state.selected, model);
  els.selectedButton.disabled =
    !areaId || !state.indexes.areas.has(areaId);
  els.allAreasButton.disabled =
    state.activeAreas.size === state.graph.areas.length;
  els.resetButton.disabled =
    state.activeAreas.size === 0 &&
    !state.selected &&
    state.manualPositions.size === 0;
  els.clearFocusButton.disabled = !state.selected;
  els.fitButton.disabled =
    state.activeAreas.size === 0 || model.nodes.length === 0;
  els.relayoutButton.disabled =
    state.activeAreas.size === 0 || model.nodes.length === 0;
}

function activateSelectedOnly(renderAll) {
  const id = selectedAreaId(state.graph, state.selected, state.currentModel);
  if (!id || !state.indexes.areas.has(id)) return;
  state.activeAreas = new Set([id]);
  renderAll({ fit: true, relayout: true });
}

function activateAllAreas(renderAll) {
  state.activeAreas = new Set(
    state.graph.areas.map((area) => area.id),
  );
  renderAll({ fit: true, relayout: true });
}

function resetExplorer(renderAll) {
  state.activeAreas = new Set();
  state.collapsedFacets = new Set();
  state.selected = null;
  state.manualPositions = new Map();
  state.positions = new Map();
  state.viewBox = null;
  state.layoutKey = "";
  els.searchInput.value = "";
  hideSearch();
  renderAll({ fit: true, relayout: true });
}

function clearFocus(renderAll) {
  state.selected = null;
  renderAll();
}

function fitGraph() {
  if (!state.currentModel?.nodes.length) return;
  const bounds = graphBounds(
    state.currentModel.nodes,
    state.positions,
    state.currentFrames,
    state.routes,
  );
  state.viewBox = fitBoundsToViewport(bounds);
  applyViewBox();
}

function relayoutGraph(renderAll) {
  state.manualPositions = new Map();
  state.layoutKey = "";
  renderAll({ fit: true, relayout: true });
}
