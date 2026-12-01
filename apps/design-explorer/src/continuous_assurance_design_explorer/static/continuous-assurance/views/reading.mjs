import { setDocumentTitle } from "/assets/design-explorer/shell.js";
import { breadcrumbs, originStrip, readingDiagnostics as diagnostics } from "../components.mjs";
import { button, element, replace, wireTabKeyboard } from "../dom.mjs";
import { revealFragment } from "../fragment-navigation.mjs";
import { outlineSections } from "../reading-outline.mjs";
import { readScopedState, rememberOrigin, writeScopedState } from "../state.mjs";
import { mapHref, navigationTargetId } from "../routing.mjs";
import { areaIcon } from "/assets/design-explorer/icons.js";
import { setCorpusNavigation } from "../navigation.mjs";
import { overviewHref } from "../workspace.mjs";
import { perspectiveBody } from "./perspective.mjs";
import { topicTypeLabel } from "../labels.mjs";
import { articleContent } from "./article.mjs";
import { sourceReference } from "./evidence.mjs";
import { connectionPage, locationText } from "./connections.mjs";

function articleBody(payload) {
  const article = payload.article;
  const { content, titleAnchor } = articleContent(payload, document.querySelector(".ca-reading-header h1"));
  const retained = new Set([...content.querySelectorAll("[id]:not([data-fragment-reveal])")].map(node => node.id));
  retained.add(titleAnchor);
  const outline = element("nav", { className: "ca-aspect-outline", attrs: { "aria-label": "On this page" } },
    element("h2", { text: "On this page" }),
    element("ol", {}, outlineSections(article.outline.filter(item => retained.has(item.anchor)), titleAnchor).map(item => element("li", { dataset: { headingLevel: item.level } },
      element("a", { href: `#${item.anchor}`, text: item.label }),
      item.children.length ? element("ol", {}, item.children.map(child =>
        element("li", { dataset: { headingLevel: child.level } }, element("a", { href: `#${child.anchor}`, text: child.label })),
      )) : null,
    ))),
  );
  return element("div", { className: "ca-article-layout" }, outline, content);
}

function sourceBody(payload) {
  const peers = (payload.aspects || []).flatMap(aspect => aspect.evidence.map(item => item.content))
    .filter(source => source.source === "local-files");
  return element("section", { className: "ca-source-panel" },
    element("h2", { text: "Source & evidence" }),
    payload.source_location ? element("code", { text: locationText(payload.source_location) }) : null,
    payload.source_file ? element("code", { text: `${payload.source_file.repository} · ${payload.source_file.path}` }) : null,
    ...payload.context.provenance.repositories.map(repo => element("p", {},
      element("strong", { text: repo.id }), " · ",
      element("code", { text: repo.revision || "Local tooling resources captured for this snapshot" }))),
    ...(payload.aspects || []).map(aspect => element("details", { className: "ca-source-disclosure" },
      element("summary", { text: aspect.label }),
      element("code", { text: locationText(aspect.source_location) }),
      element("p", { text: aspect.aspect_kind }),
      aspect.evidence.length ? element("ul", {}, aspect.evidence.map(evidence => element("li", {},
        element("strong", { text: evidence.content.title || evidence.id }),
        sourceReference(evidence.content, peers),
        element("pre", {}, element("code", { text: JSON.stringify(evidence.content, null, 2) })),
      ))) : element("p", { text: "No evidence references are declared for this Aspect." }),
    )),
    diagnostics(payload.article?.diagnostics), diagnostics(payload.diagnostics),
  );
}

function supportingBody(payload) {
  return element("section", {},
    element("h2", { text: "Supporting material" }),
    element("ul", {}, payload.article.links.map(item => element("li", {}, element("a", { href: item.href, text: item.label })))),
    element("ul", {}, payload.article.diagrams.map(item => element("li", {}, element("a", { href: item.href, text: item.label })))),
    diagnostics(payload.article.diagnostics),
  );
}

function diagramBody(payload) {
  const value = payload.diagram;
  const contents = element("div", { className: "ca-reading-diagram" });
  if (value.svg) {
    // Isolate diagram CSS and disallow script, network access, and navigation.
    const frame = element("iframe", { attrs: { sandbox: "", title: `${payload.label} diagram` } });
    frame.srcdoc = '<!doctype html><meta http-equiv="Content-Security-Policy" content="default-src \'none\'; style-src \'unsafe-inline\'; img-src data:"><style>body{margin:0;height:100vh}svg{display:block;width:100%;height:100%;max-width:none!important}</style>' + value.svg;
    contents.append(frame);
  }
  const viewport = element("div", { className: "ca-reading-diagram-viewport" }, contents);
  const zoom = element("input", { type: "range", attrs: { min: 50, max: 200, value: 100, "aria-label": "Diagram zoom" } });
  zoom.addEventListener("input", () => {
    contents.style.width = `${zoom.value}%`;
    contents.style.height = `${zoom.value}%`;
  });
  const fit = button("Fit diagram", { className: "ca-action-link" });
  fit.addEventListener("click", () => {
    zoom.value = 100;
    contents.style.width = "100%";
    contents.style.height = "100%";
    viewport.scrollTo(0, 0);
  });
  return element("section", {},
    value.svg ? element("div", { className: "ca-reading-diagram-tools" }, fit, zoom) : null,
    value.svg ? viewport : element("p", { text: "The diagram could not be rendered. Its captured source remains available below." }),
    diagnostics(value.diagnostics),
    element("details", { className: "ca-source-disclosure" }, element("summary", { text: "Diagram source" }),
      element("code", { text: `${value.source_file.repository} · ${value.source_file.path}` }), element("pre", {}, element("code", { text: value.source }))),
  );
}

function readingPanels(root, payload) {
  const panels = new Map([["article", ["Article", () => articleBody(payload)]]]);
  if (payload.article.links.length || payload.article.diagrams.length || payload.article.diagnostics.length) {
    panels.set("supporting", ["Supporting material", () => supportingBody(payload)]);
  }
  panels.set("source", ["Source & diagnostics", () => sourceBody(payload)]);
  const tablist = element("div", { className: "ca-reading-tabs", attrs: { role: "tablist", "aria-label": "Reading views" } });
  const body = element("section", { className: "ca-tab-panel", attrs: { role: "tabpanel", id: "reading-panel" } });
  const buttons = new Map();
  const activate = id => {
    if (!panels.has(id)) id = "article";
    for (const [key, tab] of buttons) {
      tab.setAttribute("aria-selected", String(key === id));
      tab.tabIndex = key === id ? 0 : -1;
      tab.classList.toggle("is-active", key === id);
    }
    body.setAttribute("aria-labelledby", `reading-tab-${id}`);
    body.replaceChildren(panels.get(id)[1]());
    writeScopedState("reading", payload.id, { panel: id });
  };
  for (const [id, [text]] of panels) {
    const tab = button(text, { className: "ca-tab", attrs: { role: "tab", id: `reading-tab-${id}`, "aria-controls": "reading-panel" } });
    tab.addEventListener("click", () => activate(id));
    buttons.set(id, tab); tablist.append(tab);
  }
  root.append(tablist, body);
  wireTabKeyboard(buttons, activate);
  activate(window.location.hash ? "article" : readScopedState("reading", payload.id).panel || "article");
  window.addEventListener("hashchange", () => {
    activate("article"); revealFragment(root, window.location.hash);
  });
  revealFragment(root, window.location.hash);
}

function renderReading(root, payload, services) {
  const title = payload.lens_result?.lens.title || (payload.view === "facet-connection" ? "Connections" : payload.label);
  const connected = ["connected-model", "facet-connection"].includes(payload.view);
  const incompleteMessage = payload.view === "perspective"
    ? "This Perspective has incomplete context. Some scopes, query results, or governing definitions were unavailable."
    : payload.view === "facet"
    ? "Some information about this topic is unavailable. The captured article remains readable. See Diagnostics for the gap, or use Show in design graph to inspect related information."
    : "This selection is incomplete. Some scopes or query results were unavailable; displayed counts are not exhaustive.";
  setDocumentTitle(title);
  replace(root, breadcrumbs([
    { label: "Overview", href: "/" },
    { label: payload.context.system.label, href: overviewHref(payload.workspace) || "/" },
    ...(payload.view === "perspective" ? [] : [{ label: payload.context.perspective.label, href: payload.context.perspective.href }]),
    { label: payload.label, current: true },
  ]), originStrip(payload.id),
  element("header", { className: "ca-model-item-hero ca-reading-header" },
    areaIcon(payload.context.area_id, { badge: true }),
    element("div", { className: "ca-reading-title" },
      element("div", { className: "ca-kicker", text: payload.view === "facet" ? `Topic · ${topicTypeLabel(payload.facet_kind)}` : connected ? "Connected view" : payload.view }),
      element("h1", { text: title })),
    element("a", { className: "ca-action-link", text: "Show in design graph", href: mapHref(payload.snapshot_id,
      ["perspective", "facet", "facet-connection", "connected-model"].includes(payload.view) ? payload.id : payload.context.perspective.id) })),
  payload.complete || connected ? null : element("p", { className: "ca-notice ca-notice-warning", attrs: { role: "status" }, text: incompleteMessage }),
  connected ? null : diagnostics(payload.diagnostics),
  connected ? diagnostics(payload.lens_diagnostics) : null,
  diagnostics(payload.navigation_diagnostics));
  if (payload.view !== "perspective") setCorpusNavigation(payload);
  if (connected) root.append(connectionPage(payload, services, diagnostics));
  else if (payload.view === "perspective") root.append(perspectiveBody(payload, services));
  else if (payload.view === "diagram") root.append(diagramBody(payload));
  else readingPanels(root, payload);
  root.addEventListener("click", event => {
    const anchor = event.target.closest("a");
    if (!anchor || !anchor.getAttribute("href")?.startsWith("/continuous-assurance/")) return;
    const href = new URL(anchor.href);
    if (anchor.closest(".ca-origin-strip")) return;
    const targetId = navigationTargetId(href);
    if (targetId && (targetId !== payload.id || (!connected && href.searchParams.has("focus_id")))) rememberOrigin({ targetId, originHref: services.currentHref(), originLabel: payload.label, predicate: "navigation" });
  });
  root.dataset.view = payload.view;
  root.dataset.reader = "corpus";
  root.dataset.snapshotId = payload.snapshot_id;
  root.setAttribute("aria-busy", "false");
}

export { renderReading, locationText };
