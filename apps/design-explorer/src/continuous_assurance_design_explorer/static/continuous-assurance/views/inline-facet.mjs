// Load a captured Facet only when opened, retaining its article for this page.
import { readingDiagnostics } from "../components.mjs";
import { button, element, isUnmodifiedClick } from "../dom.mjs";
import { mapHref, apiHrefForLocation, payloadMatchesRoute, routeForLocation } from "../routing.mjs";
import { articleContent } from "./article.mjs";

function nestHeadings(content, titleLevel) {
  for (const heading of content.querySelectorAll("h1, h2, h3, h4, h5, h6")) {
    const level = Math.max(titleLevel + 1, Number(heading.tagName.slice(1)) + titleLevel - 1);
    const nested = element(`h${Math.min(level, 6)}`);
    for (const attribute of heading.attributes) nested.setAttribute(attribute.name, attribute.value);
    if (level > 6) nested.setAttribute("aria-level", String(level));
    nested.append(...heading.childNodes);
    heading.replaceWith(nested);
  }
}

function scopeAnchors(content, title, facet) {
  // Captured line anchors repeat across files. Keep every open article distinct.
  const anchors = new Map();
  for (const node of [title, ...content.querySelectorAll("[id]")]) {
    if (!node.id) continue;
    const original = node.id;
    node.id = `facet-${encodeURIComponent(facet.id)}-${original}`;
    anchors.set(original, node);
  }
  const page = new URL(facet.href, window.location.origin);
  for (const link of content.querySelectorAll("a[href]")) {
    const target = new URL(link.getAttribute("href"), page);
    if (target.origin !== page.origin || target.pathname !== page.pathname || target.search !== page.search) continue;
    const heading = anchors.get(target.hash.slice(1));
    if (!heading) continue;
    // Copies and new tabs keep the canonical article; ordinary clicks stay here.
    link.href = target.href;
    link.addEventListener("click", event => {
      if (!isUnmodifiedClick(event)) return;
      event.preventDefault();
      if (heading.dataset.fragmentReveal !== undefined) heading.hidden = false;
      heading.setAttribute("tabindex", "-1");
      heading.focus({ preventScroll: true });
      heading.scrollIntoView({ block: "start" });
    });
  }
}

export function facetArticle(facet, { services, titleLevel, footer, inGraph = false }) {
  const title = element(`h${titleLevel}`, { id: `facet-${encodeURIComponent(facet.id)}-title`, text: facet.label });
  const status = element("p", { className: "ca-facet-status",
    attrs: { role: "status", "aria-live": "polite", "aria-atomic": "true" } });
  const body = element("div", { className: "ca-facet-content" });
  let loaded = false;
  let pending = false;
  const load = async () => {
    if (loaded || pending) return;
    pending = true;
    body.setAttribute("aria-busy", "true");
    status.textContent = `Loading ${facet.label}…`;
    body.replaceChildren(element("p", { text: "Loading topic…" }));
    try {
      const location = new URL(facet.href, window.location.origin);
      const payload = await services.fetchPage(apiHrefForLocation(location));
      if (!payloadMatchesRoute(routeForLocation(location), payload)
          || payload.id !== facet.id || payload.snapshot_id !== location.searchParams.get("snapshot_id")) {
        throw new Error("The service returned a different topic. Retry to load this article.");
      }
      const { content } = articleContent(payload, title);
      nestHeadings(content, titleLevel);
      scopeAnchors(content, title, facet);
      content.setAttribute("aria-labelledby", title.id);
      const notice = payload.complete ? null : element("p", { className: "ca-notice ca-notice-warning", attrs: { role: "status" },
        text: "Some information about this topic is unavailable. The captured article remains readable. See Diagnostics for the gap."
          + (inGraph ? "" : " Use Show in design graph to inspect related information.") });
      body.replaceChildren();
      body.append(element("div", {}, notice,
        readingDiagnostics([...(payload.diagnostics || []), ...(payload.article.diagnostics || [])]),
        content, footer?.(payload)));
      loaded = true;
      status.textContent = `${facet.label} loaded.`;
    } catch (error) {
      if (services.handleApiError?.(error)) return;
      const retry = button("Retry", { className: "ca-action-link" });
      retry.addEventListener("click", load);
      status.textContent = `${facet.label} could not be loaded. ${error.message}`;
      body.replaceChildren(element("div", { className: "ca-inline-facet-error" },
        element("p", { text: error.message }), retry));
    } finally {
      pending = false;
      body.setAttribute("aria-busy", "false");
    }
  };
  return { title, status, body, load };
}

export function inlineFacet(facet, { open, onToggle, services }) {
  const { title, status, body, load } = facetArticle(facet, { services, titleLevel: 3,
    footer: payload => element("div", { className: "ca-facet-reading-links" },
      payload.article.diagrams.map(diagram => element("a", { href: diagram.href, text: diagram.label })),
      element("a", { className: "ca-facet-page-link", href: facet.href, text: "Open full article" }),
      element("a", { href: mapHref(payload.snapshot_id, payload.id), text: "Show in design graph" })),
  });
  const details = element("details", { className: "ca-facet-disclosure", dataset: { facetId: facet.id } },
    element("summary", {}, title), status, body);
  const loadIfOpen = () => {
    if (details.open && details.isConnected && !details.closest("[hidden]")) load();
  };
  details.open = open;
  details.addEventListener("toggle", () => {
    onToggle(details.open);
    loadIfOpen();
  });
  return { element: element("li", {}, details), loadIfOpen };
}
