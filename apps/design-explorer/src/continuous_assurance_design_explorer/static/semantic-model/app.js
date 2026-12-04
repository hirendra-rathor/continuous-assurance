import { installPaneDividers } from "/assets/design-explorer/pane-dividers.js";
import { fetchSemanticGraph } from "./api.js";
import {
  installCommandEvents,
  updateCommands,
} from "./commands.js";
import { escapeHtml, paragraph } from "./dom.js";
import { renderGraph } from "./graph_render.js";
import { renderInspector } from "./inspector.js";
import { installGraphInteractions } from "./interactions.js";
import { indexes, normalizeGraph, visibleModel } from "./model.js";
import { aspectOwners, retainedSelection } from "./projection.js";
import {
  hideSearch,
  installSearchEvents,
  renderSearch,
} from "./search.js";
import { renderSidebar } from "./sidebar.js";
import { els, state } from "./state.js";

let graphInteractions;

function renderAll({ fit = false, relayout = false } = {}) {
  if (!state.graph) return;
  const model = visibleModel(state.graph, state);
  state.currentModel = model;
  state.selected = retainedSelection(state.graph, model, state.selected);
  renderSidebar({ onChange: renderAll });
  renderGraphView(model, { fit, relayout });
  renderInspectorView(model);
  renderSearch(selectSearchResult);
  updateCommands(model);
}

function renderGraphView(
  model = state.currentModel,
  { fit = false, relayout = false } = {},
) {
  renderGraph(model, {
    fit,
    relayout,
    onNodePointerDown: graphInteractions?.beginNodeDrag,
    onSelect: selectAndRender,
    onToggleFacet: toggleFacet,
  });
}

function renderInspectorView(model = state.currentModel) {
  renderInspector(model, { onChange: renderAll });
}

function selectAndRender(selection) {
  if (state.suppressNextClick) { state.suppressNextClick = false; return; }
  state.selected = selection;
  renderAll();
}

function toggleFacet(id) {
  if (state.collapsedFacets.has(id)) state.collapsedFacets.delete(id);
  else state.collapsedFacets.add(id);
  state.selected = { type: "node", id };
  renderAll({ relayout: true });
}

function selectSearchResult(result) {
  state.collapsedFacets.delete(aspectOwners(state.graph).get(result.id));
  state.selected = { type: result.type, id: result.id };
  els.searchInput.value = "";
  hideSearch();
  renderAll();
}

async function loadGraph() {
  try {
    const payload = await fetchSemanticGraph();
    state.graph = normalizeGraph(payload);
    state.indexes = indexes(state.graph);
    state.activeAreas = new Set();
    state.selected = null;
    const requestedArea = new URLSearchParams(window.location.search).get(
      "area",
    );
    if (requestedArea && state.indexes.areas.has(requestedArea)) {
      state.activeAreas.add(requestedArea);
      state.selected = { type: "area", id: requestedArea };
    }
    const requestedNode = new URLSearchParams(window.location.search).get("node");
    if (requestedNode && state.indexes.nodes.has(requestedNode)) {
      const node = state.indexes.nodes.get(requestedNode);
      state.activeAreas.add(node.area_id);
      state.selected = { type: "node", id: requestedNode };
    }
    state.positions = new Map();
    state.manualPositions = new Map();
    state.regionSlots = new Map();
    state.layoutKey = "";
    state.viewBox = null;
    const unavailable = state.graph.areas.filter(area => !area.available);
    els.serverStatus.hidden = unavailable.length === 0 && state.graph.areas.length > 0;
    els.serverStatus.className = "server-status";
    els.serverStatus.textContent = unavailable.length ? `Definitions unavailable: ${unavailable.map(area => area.label).join(", ")}.`
      : state.graph.areas.length ? "" : "No areas are configured.";
    renderAll({ fit: true, relayout: true });
  } catch (error) {
    renderLoadError(
      error instanceof Error ? error.message : String(error),
    );
  }
}

function renderLoadError(message) {
  els.serverStatus.hidden = false;
  els.serverStatus.className = "server-status error";
  els.serverStatus.textContent = "Definitions unavailable";
  els.areasList.replaceChildren();
  els.graphSvg.replaceChildren();
  els.graphStats.textContent = "";
  els.inspector.innerHTML = `
    <div class="inspector-header">
      <div class="inspector-kicker">Load error</div>
      <h2>Design graph vocabulary unavailable</h2>
    </div>
    <div class="error-panel">${escapeHtml(message)}</div>
    ${paragraph(
      "Run ca browse from the source checkout and check the terminal for details.",
    )}
  `;
}

installPaneDividers(document.querySelector(".app-shell"), 400, {
  left: { pane: document.getElementById("explorerControls"), min: 200, max: 420 },
  right: { pane: document.getElementById("explorerInspector"), min: 240, max: 520 },
});
graphInteractions = installGraphInteractions({
  renderAll,
  renderInspector: renderInspectorView,
});
installCommandEvents({ renderAll });
installSearchEvents({ onSelect: selectSearchResult });
loadGraph();
