import { areaDisplayLabel } from "../semantic-model/normalization.js";
import { details, escapeHtml, kv, paragraph } from "../semantic-model/dom.js";
import { definitionLink, installFieldControls, renderFields, renderPredicateConstraints } from "../semantic-model/definition_views.js";
import { element, plural } from "./shell.js";
import { readerLocation, readerSelection, sameAreaLocation } from "./area-reader-state.js";

function kindLink(definition, id, label, baseUrl) {
  const owner = definition.facet_kinds.find(facet => facet.id === id || facet.aspects.some(aspect => aspect.id === id));
  if (!owner) return definitionLink(definition.id, id, label);
  const href = readerLocation(baseUrl, owner.id, owner.id === id ? null : id);
  return `<a href="${escapeHtml(href)}" data-read-kind>${escapeHtml(label)}</a>`;
}

function relationships(definition, facet, labels, baseUrl) {
  const sources = new Set([facet.id, ...facet.aspects.map(aspect => aspect.id)]);
  const predicates = definition.predicates.filter(predicate => predicate.source_kinds.some(kind => sources.has(kind)));
  const links = kinds => kinds.map(kind => kindLink(definition, kind, labels.get(kind) || kind, baseUrl)).join(" or ");
  if (!predicates.length) return "";
  return `<section class="area-reader-relationships">
    <h3>Permitted relationships</h3>
    <p>These definitions describe allowed connections. They do not assert relationships between system instances.</p>
    ${predicates.map(predicate => `<div class="area-reader-relationship">
      <h4>${escapeHtml(predicate.label || predicate.id.split(":").at(-1).replaceAll("-", " "))}</h4>
      <p class="area-reader-endpoints">
        ${links(predicate.source_kinds)}
        <span aria-hidden="true"> → </span><span class="visually-hidden"> to </span>
        ${links(predicate.target_kinds)}
      </p>
      ${paragraph(predicate.meaning)}
      ${details("Relationship constraints", `${renderPredicateConstraints(predicate)}${kv("Predicate", predicate.id)}`)}
    </div>`).join("")}
  </section>`;
}

function articleMarkup(area, facet, labels, baseUrl) {
  const definition = area.definition;
  const index = definition.facet_kinds.indexOf(facet);
  const next = definition.facet_kinds[index + 1];
  return `<div class="area-reader-article-inner">
    <header class="area-reader-article-header">
      <div class="section-kicker">Topic type</div>
      <h2 tabindex="-1">${escapeHtml(facet.label)}</h2>
      <p class="area-reader-meta">${escapeHtml(areaDisplayLabel(area.label))} · Release ${escapeHtml(definition.version)} · ${plural(facet.aspects.length, "section type")}</p>
      <p class="area-reader-concern">${escapeHtml(facet.concern)}</p>
      <span class="area-reader-explorer">${definitionLink(definition.id, facet.id, "Explore this definition")}</span>
    </header>
    <section class="area-reader-boundary">
      <h3>Topic scope</h3>${paragraph(facet.boundary)}
    </section>
    <div class="area-reader-field-tools" role="group" aria-label="All section fields">
      <span>Section definitions</span>
      <button type="button" data-reader-fields="expand">Expand all fields</button>
      <button type="button" data-reader-fields="collapse">Collapse all fields</button>
    </div>
    ${facet.aspects.map((aspect, number) => `<section class="area-reader-aspect" data-aspect-id="${escapeHtml(aspect.id)}">
      <div class="area-reader-aspect-meta"><span>Section ${String(number + 1).padStart(2, "0")}</span>
        <span>${aspect.required ? "Required" : "When applicable"}</span></div>
      <h3 tabindex="-1">${escapeHtml(aspect.label)}</h3>
      ${paragraph(aspect.meaning)}
      <p class="area-reader-multiplicity">${escapeHtml(aspect.multiplicity)}</p>
      <details class="area-reader-fields"><summary>Field structure <span>${plural(aspect.fields.length, "field")}</span></summary>
        ${renderFields(aspect.fields)}</details>
      <span class="area-reader-explorer">${definitionLink(definition.id, aspect.id, "Explore this definition")}</span>
    </section>`).join("")}
    ${!facet.aspects.length ? paragraph("This topic type has no sections.") : ""}
    ${relationships(definition, facet, labels, baseUrl)}
    <div class="area-reader-identity">${details("Definition identifier", `<code>${escapeHtml(facet.id)}</code>`)}</div>
  </div>
  <footer class="area-reader-footer"><span>${escapeHtml(areaDisplayLabel(area.label))} definitions</span>
    ${next ? kindLink(definition, next.id, `Next topic type: ${next.label} →`, baseUrl) : ""}</footer>`;
}

// Area-page navigation owns selection and retains article DOM across facet changes.
// Shared rendering continues to own recursive field structure and field controls.
export function createAreaReader(container, area, areas, navigate) {
  const definition = area.definition;
  const facets = definition?.facet_kinds || [];
  const articles = new Map();
  const labels = new Map(areas.flatMap(item => (item.definition?.facet_kinds || []).flatMap(facet =>
    [[facet.id, facet.label], ...facet.aspects.map(aspect => [aspect.id, aspect.label])])));
  let selection = null;
  let requestedFacet = null;
  let requestedAspect = null;
  if (!definition) return null;
  container.hidden = false;
  container.innerHTML = `<div class="area-reader-heading"><div><h2>Topic definitions</h2>
      <p>The formal definitions call a topic a facet and a section an aspect.</p></div>
      <a href="#areaDefinitionHeading" data-reader-overview>Definition overview</a></div>
    <p class="area-reader-status" role="status" aria-live="polite"></p>
    ${facets.length ? `<div class="area-reader-layout"><aside class="area-reader-sidebar">
      <nav aria-label="Topic and section types"></nav>
    </aside><div class="area-reader-main"></div></div>` : paragraph("This area defines no topic types.")}`;
  const status = container.querySelector(".area-reader-status");
  const nav = container.querySelector("nav");
  const main = container.querySelector(".area-reader-main");

  function open(url) {
    requestedFacet = url.searchParams.get("facet");
    requestedAspect = url.searchParams.get("aspect");
    const resolved = readerSelection(definition, url);
    status.textContent = resolved.message;
    status.hidden = !resolved.message;
    if (!resolved.facet) return;
    const facet = resolved.facet;
    if (selection?.facet.id !== facet.id) {
      if (!articles.has(facet.id)) {
        const article = element("article", { className: "area-reader-article definition-content" });
        article.dataset.facetId = facet.id;
        article.innerHTML = articleMarkup(area, facet, labels, url);
        installFieldControls(article);
        articles.set(facet.id, article);
      }
      main.replaceChildren(articles.get(facet.id));
      nav.innerHTML = `<h3>Topic types</h3><ul>${facets.map(item => `<li>
        <a href="${escapeHtml(readerLocation(url, item.id))}" data-read-kind data-facet-id="${escapeHtml(item.id)}"
          ${item.id === facet.id ? 'aria-current="page"' : ""}>${escapeHtml(item.label)}</a>
        ${item.id === facet.id ? `<ol>${item.aspects.map(aspect => `<li>
          <a href="${escapeHtml(readerLocation(url, item.id, aspect.id))}" data-read-kind data-aspect-id="${escapeHtml(aspect.id)}">${escapeHtml(aspect.label)}</a>
        </li>`).join("")}</ol>` : ""}
      </li>`).join("")}</ul>`;
    }
    for (const link of nav.querySelectorAll("[data-aspect-id]")) {
      if (link.dataset.aspectId === resolved.aspect?.id) link.setAttribute("aria-current", "location");
      else link.removeAttribute("aria-current");
    }
    selection = resolved;
  }

  function reveal(focus = false) {
    if (!selection) return;
    const target = selection.message ? container : selection.aspect
      ? [...main.querySelectorAll(".area-reader-aspect")].find(section => section.dataset.aspectId === selection.aspect.id)
      : main;
    target.scrollIntoView({ block: "start" });
    if (focus) (selection.aspect ? target.querySelector("h3") : main.querySelector("h2")).focus({ preventScroll: true });
  }

  container.addEventListener("click", event => {
    const anchor = event.target.closest("a");
    if (anchor?.hasAttribute("data-reader-overview")) {
      event.preventDefault();
      document.getElementById("areaDefinitionHeading").scrollIntoView({ block: "start" });
    } else if (anchor?.hasAttribute("data-read-kind") && !event.button
        && !event.metaKey && !event.ctrlKey && !event.shiftKey && !event.altKey) {
      event.preventDefault();
      if (sameAreaLocation(anchor.href, window.location.href)) reveal(true);
      else navigate(new URL(anchor.href));
    }
    const button = event.target.closest("[data-reader-fields]");
    if (button) {
      for (const detail of main.querySelectorAll(".area-reader-fields, .area-reader-fields details")) {
        detail.open = button.dataset.readerFields === "expand";
      }
    }
  });

  return {
    open, reveal,
    location: url => readerLocation(url, requestedFacet, requestedAspect),
  };
}
