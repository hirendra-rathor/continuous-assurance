import { createDiagramSurface } from "/mermaid-core/graph.js";
import { selectionDetails } from "/mermaid-core/focus.js";
import { graphSvg, state } from "/mermaid-core/state.js";
import { element, fetchJson } from "./shell.js";

// This controller owns area navigation. The shared Mermaid surface owns graph
// layout, selection, focus, node dragging, and viewport interaction.
export function createAreaGraphs(areaId, navigate) {
  const get = id => document.getElementById(id);
  const panel = get("areaGraphsPanel"), list = get("areaGraphsList"), status = get("areaGraphsStatus");
  const graphView = get("areaGraphView"), documentView = get("areaGraphDocument");
  const cache = new Map(), viewports = new Map();
  let catalog = null, catalogRequest = null, current = null, requestNumber = 0, lastUrl = null;
  let articleState = null, graphHref = null;
  const api = (view, values = {}) => `/api/design-explorer/semantic-areas/${view}?${new URLSearchParams({area_id: areaId, ...values})}`;
  const sourceLink = link => element("a", { href: link.href, text: link.label });
  const surface = createDiagramSurface({
    onSelect: selection => { state.selected = selection; surface.applySelection(); showSelection(); },
    onLayoutChange: () => { get("areaGraphRestore").disabled = !state.layoutChanged; },
  });
  graphSvg.addEventListener("selection-change", () => { surface.applySelection(); showSelection(); });

  function showSelection() {
    const host = get("areaGraphSelection");
    const details = selectionDetails(state.diagram?.graph, state.selected);
    host.replaceChildren();
    get("areaGraphFitSelection").disabled = !details;
    get("areaGraphClear").disabled = !details;
    if (!details) return;
    host.append(element("strong", {text: details.label || details.id}));
    if (state.selected.type === "node") {
      for (const link of current?.node_links || []) {
        if (link.node_id === state.selected.id) host.append(sourceLink(link));
      }
    }
  }

  function saveViewport() {
    if (current?.diagram && state.viewBox) viewports.set(current.id, {box:{...state.viewBox}, selected:state.selected});
  }

  function message(text, retry = null) {
    status.replaceChildren();
    if (text) status.append(element("span", {text}));
    if (retry) {
      const button = element("button", {type:"button", className:"area-graphs-retry", text:"Retry"});
      button.addEventListener("click", retry); status.append(" ", button);
    }
  }

  function catalogIssues(inventory) {
    return [...inventory.diagnostics, ...inventory.graphs.flatMap(graph => graph.diagnostics)];
  }

  function retry() {
    const id = lastUrl.searchParams.get("graph");
    saveViewport();
    cache.delete(id);
    if (current?.id === id) current = null;
    catalog = null;
    open(lastUrl);
  }

  function readyMessage(inventory, diagnostics = []) {
    const issues = [...catalogIssues(inventory), ...diagnostics];
    message([...new Set(issues.map(d => d.message))].join(" "), issues.length ? retry : null);
  }

  function disableCanvas() {
    get("areaGraphCanvas").hidden = true;
    get("areaGraphHelp").hidden = true;
    for (const button of graphView.querySelectorAll(".area-graph-tools button")) button.disabled = true;
    get("areaGraphCopy").disabled = !graphHref;
  }

  function renderGraphDetails(payload, entry) {
    graphHref = entry.href;
    graphView.hidden = false;
    get("areaGraphTitle").textContent = entry.label;
    get("areaGraphQuestion").textContent = entry.question;
    get("areaGraphSelection").replaceChildren();
    get("areaGraphSource").textContent = payload.source;
    get("areaGraphCanvas").hidden = !payload.diagram;
    get("areaGraphHelp").hidden = !payload.diagram;
    for (const button of graphView.querySelectorAll(".area-graph-tools button")) button.disabled = !payload.diagram;
    get("areaGraphCopy").disabled = false;
    get("areaGraphRestore").disabled = !payload.diagram || !state.layoutChanged;
    const basis = get("areaGraphBasis");
    basis.replaceChildren();
    if (payload.basis.length) {
      basis.append(element("h3", {text:"Explained by"}));
      const links = element("ul");
      for (const link of payload.basis) { const row = element("li"); row.append(sourceLink(link)); links.append(row); }
      basis.append(links);
    }
  }

  function scrollArticle(url, article) {
    if (!url.hash) { documentView.scrollIntoView({block:"start"}); return; }
    let fragment;
    try { fragment = decodeURIComponent(url.hash.slice(1)); } catch { fragment = ""; }
    const anchor = article.anchors[fragment] || fragment;
    const heading = [...get("areaGraphArticle").querySelectorAll("[id]")].find(node => node.id === anchor);
    if (heading) heading.scrollIntoView({block:"start"});
    else {
      documentView.scrollIntoView({block:"start"});
      message("The requested section is unavailable; the explanation is shown from the beginning.");
    }
  }

  async function loadCatalog() {
    if (catalog) return catalog;
    if (!catalogRequest) catalogRequest = fetchJson(api("graphs")).finally(() => { catalogRequest = null; });
    const result = await catalogRequest;
    if (!catalogIssues(result).length) catalog = result;
    list.replaceChildren();
    const common = result.graphs.filter(graph => graph.group === "overview");
    const specific = result.graphs.filter(graph => graph.group !== "overview");
    for (const [title, graphs] of [["Overview", common], ["Area-specific views", specific]]) {
      if (!graphs.length) continue;
      list.append(element("h3", {text:title}));
      for (const graph of graphs) {
        const link = sourceLink(graph); link.dataset.graphId = graph.id; list.append(link);
      }
    }
    return result;
  }

  async function open(url) {
    lastUrl = new URL(url);
    const request = ++requestNumber;
    const returningFromArticle = !documentView.hidden;
    if (returningFromArticle && articleState
        && articleState.path === url.searchParams.get("document")
        && articleState.graph === url.searchParams.get("graph")) {
      message(articleState.article.diagnostics.map(d=>d.message).join(" "));
      scrollArticle(url, articleState.article);
      return;
    }
    graphView.hidden = true;
    documentView.hidden = true;
    graphHref = null;
    get("areaGraphCopy").disabled = true;
    try {
      if (!catalog) message("Loading graphs…");
      const inventory = await loadCatalog();
      if (request !== requestNumber) return;
      const id = url.searchParams.get("graph") || inventory.graphs[0]?.id;
      const entry = inventory.graphs.find(graph => graph.id === id);
      if (!entry) {
        const issues = catalogIssues(inventory);
        message(issues.length ? issues.map(d=>d.message).join(" ") :
          id ? "This graph is unavailable. Choose another graph." : "No explanation graphs are available for this area.",
          issues.length ? retry : null);
        return;
      }
      for (const link of list.querySelectorAll("[data-graph-id]")) {
        if (link.dataset.graphId === id) link.setAttribute("aria-current", "page");
        else link.removeAttribute("aria-current");
      }
      if (!url.searchParams.has("graph")) {
        url.searchParams.set("graph", id);
        window.history.replaceState(window.history.state, "", url);
      }
      lastUrl = new URL(url);
      const path = url.searchParams.get("document");
      if (path) {
        documentView.hidden = false;
        get("areaGraphReturn").href = entry.href;
        if (articleState?.path !== path || articleState?.graph !== id) {
          articleState = null;
          get("areaGraphArticle").replaceChildren();
          get("areaGraphDocumentTitle").textContent = "";
          message("Loading explanation…");
          const article = await fetchJson(api("explanation", {path, graph_id:id}));
          if (request !== requestNumber) return;
          get("areaGraphDocumentTitle").textContent = article.label;
          get("areaGraphArticle").innerHTML = article.html;
          articleState = {path, graph:id, article};
        }
        message(articleState.article.diagnostics.map(d=>d.message).join(" "));
        scrollArticle(url, articleState.article);
        return;
      }
      if (current?.id === id) {
        renderGraphDetails(current, entry);
        showSelection();
        readyMessage(inventory, current.diagnostics);
        if (returningFromArticle) graphView.scrollIntoView({block:"start"});
        return;
      }
      saveViewport();
      message(`Rendering ${entry.label}…`);
      const payload = cache.get(id) || await fetchJson(api("graph", {graph_id:id}));
      if (request !== requestNumber) return;
      renderGraphDetails(payload, entry);
      if (!payload.diagram) {
        message(payload.diagnostics.map(d=>d.message).join(" "), retry);
        return;
      }
      state.selected = null;
      current = null;
      try {
        surface.mount(payload.diagram);
        const saved = viewports.get(id);
        if (saved) {
          state.viewBox = saved.box; state.selected = saved.selected;
          surface.applyViewBox(); surface.applySelection();
        }
      } catch (error) {
        cache.delete(id);
        state.diagram = null;
        disableCanvas();
        throw error;
      }
      current = payload;
      cache.set(id, payload);
      showSelection();
      readyMessage(inventory, payload.diagnostics);
      if (returningFromArticle) graphView.scrollIntoView({block:"start"});
    } catch (error) {
      if (request !== requestNumber) return;
      message(error.message, retry);
    }
  }

  get("areaGraphFit").addEventListener("click", () => surface.fit());
  get("areaGraphFitSelection").addEventListener("click", () => surface.fitFocus());
  get("areaGraphClear").addEventListener("click", () => { state.selected = null; surface.applySelection(); showSelection(); });
  get("areaGraphRestore").addEventListener("click", () => surface.restoreLayout());
  get("areaGraphEnlarge").addEventListener("click", event => {
    const expanded = panel.classList.toggle("area-graphs-enlarged");
    event.currentTarget.textContent = expanded ? "Restore size" : "Enlarge";
    event.currentTarget.setAttribute("aria-pressed", String(expanded)); surface.fit();
  });
  get("areaGraphCopy").addEventListener("click", async () => {
    if (!graphHref) return;
    const href = new URL(graphHref, window.location.origin).href;
    try { await navigator.clipboard.writeText(href); message("Graph link copied."); }
    catch {
      const input = element("input"); input.value = href; input.readOnly = true; input.setAttribute("aria-label", "Graph link");
      message("Copy this graph link:"); status.append(input); input.select();
    }
  });
  panel.addEventListener("click", event => {
    const anchor = event.target.closest("a[href]");
    if (!(anchor instanceof HTMLAnchorElement) || event.button || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
    let target;
    try { target = new URL(anchor.getAttribute("href"), window.location.href); } catch { return; }
    if (target.origin !== window.location.origin || target.pathname !== window.location.pathname) return;
    event.preventDefault(); navigate(target);
  });
  return { open, suspend: () => { requestNumber++; saveViewport(); } };
}
