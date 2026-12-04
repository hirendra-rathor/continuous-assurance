import { areaDisplayLabel } from "../semantic-model/normalization.js";
import { renderAreaDefinition } from "../semantic-model/definition_views.js";
import { renderDiagnostics } from "../semantic-model/inspector_components.js";
import { setAreaNavigation } from "./area-navigation.js";
import { createAreaGraphs } from "./area-graphs.js";
import { createAreaReader } from "./area-reader.js";
import { sameAreaLocation } from "./area-reader-state.js";
import {
  element,
  fetchJson,
  semanticAreaExplorerHref,
  semanticAreaIdentityFromPath,
  setDocumentTitle,
  setStatus,
} from "./shell.js";

let currentArea = null;
const areaId = semanticAreaIdentityFromPath();
const status = document.getElementById("areaStatus");
const modelTab = document.getElementById("areaModelTab");
const modelPanel = document.getElementById("areaModelPanel");
const graphsTab = document.getElementById("areaGraphsTab");
const graphsPanel = document.getElementById("areaGraphsPanel");
const tabs = [modelTab, graphsTab];
const panels = [modelPanel, graphsPanel];
const readingScroll = new Map();
const graphs = createAreaGraphs(areaId, navigate);
let activeView = "area-model";
let navigationNumber = 0;
let reader = null;
let graphLocation = null;

async function activateView(view, updateLocation = true) {
  if (!tabs.some(tab => tab.dataset.view === view)) view = "area-model";
  if (updateLocation) {
    if (activeView === view) return;
    const url = new URL(view === "graphs" && graphLocation ? graphLocation : window.location.href);
    if (view === "area-model") return navigate(reader?.location(url) || new URL(window.location.pathname, window.location.origin));
    else url.searchParams.set("view", view);
    if (view !== "graphs" || !graphLocation) url.hash = "";
    return navigate(url);
  }
  if (activeView !== view) {
    readingScroll.set(activeView, window.scrollY);
    graphs.suspend();
  }
  activeView = view;
  tabs.forEach((tab, index) => {
    const selected = tab.dataset.view === view;
    tab.setAttribute("aria-selected", String(selected));
    tab.tabIndex = selected ? 0 : -1;
    panels[index].hidden = !selected;
  });
  if (view === "area-model") reader?.open(new URL(window.location.href));
  if (view === "graphs") {
    graphLocation = new URL(window.location.href);
    if (currentArea) await graphs.open(graphLocation);
  }
}

async function navigate(url) {
  if (sameAreaLocation(url, window.location.href)) return;
  const navigation = ++navigationNumber;
  window.history.replaceState({scroll:window.scrollY}, "");
  window.history.pushState(null, "", url);
  const view = url.searchParams.get("view") || "area-model";
  const changedView = activeView !== view;
  await activateView(view, false);
  if (changedView && navigation === navigationNumber) window.scrollTo(0, readingScroll.get(view) || 0);
  else if (view === "area-model" && navigation === navigationNumber) reader?.reveal(true);
}

function installTabs() {
  for (const tab of tabs) {
    tab.addEventListener("click", () => activateView(tab.dataset.view));
    tab.addEventListener("keydown", (event) => {
      if (!["ArrowLeft", "ArrowRight"].includes(event.key)) return;
      event.preventDefault();
      const offset = event.key === "ArrowRight" ? 1 : -1;
      const next = tabs[(tabs.indexOf(tab) + offset + tabs.length) % tabs.length];
      activateView(next.dataset.view);
      next.focus();
    });
  }
  const requested = new URLSearchParams(window.location.search).get("view");
  activateView(requested || "area-model", false);
  window.history.scrollRestoration = "manual";
  window.addEventListener("popstate", async event => {
    const navigation = ++navigationNumber;
    await activateView(new URLSearchParams(window.location.search).get("view") || "area-model", false);
    if (navigation === navigationNumber && event.state?.scroll !== undefined) window.scrollTo(0, event.state.scroll);
    else if (activeView === "area-model" && navigation === navigationNumber) reader?.reveal();
  });
}

function renderArea(area, areas) {
  setAreaNavigation(areas, area.id);
  const label = `${areaDisplayLabel(area.label || area.id)} definitions`;
  setDocumentTitle(label);
  document.getElementById("areaBreadcrumb").textContent = label;
  document.getElementById("areaTitle").textContent = label;
  document.getElementById("areaDescription").textContent = (
    area.available ? `Release ${area.version} · Definitions of topics, sections, fields, and permitted relationships.`
    : "The selected definition is unavailable."
  );
  document.getElementById("openAreaExplorer").href = (
    area.explorer_href || semanticAreaExplorerHref(area.id)
  );

  const definition = document.getElementById("areaDefinition");
  definition.innerHTML =
    renderDiagnostics(area.diagnostics || []) + renderAreaDefinition(area.definition, { showKinds: false, discloseSections: true });
  reader = createAreaReader(document.getElementById("areaReader"), area, areas, navigate);
  const location = new URL(window.location.href);
  reader?.open(location);
  if (activeView === "area-model" && (location.searchParams.has("facet") || location.searchParams.has("aspect"))) reader?.reveal();
  status.hidden = area.available;
  if (!area.available) setStatus(status, "Definition unavailable", "error");
}

async function loadAreaWorkspace() {
  if (!areaId) {
    setStatus(status, "Area not selected", "error");
    return;
  }
  try {
    const areaPayload = await fetchJson("/api/design-explorer/semantic-areas");
    const areas = Array.isArray(areaPayload.areas) ? areaPayload.areas : [];
    const area = areas.find((candidate) => candidate.id === areaId);
    if (!area) throw new Error(`Semantic area is not configured: ${areaId}`);
    renderArea(area, areas);
    currentArea = area;
    if (!graphsPanel.hidden) await graphs.open(new URL(window.location.href));
  } catch (error) {
    status.hidden = false;
    setStatus(status, "Unavailable", "error");
    document.getElementById("areaDescription").textContent = (
      error instanceof Error ? error.message : String(error)
    );
    modelPanel.replaceChildren(element("div", {
      className: "error-message panel-error",
      text: error instanceof Error ? error.message : String(error),
    }));
  }
}

installTabs();
loadAreaWorkspace();
