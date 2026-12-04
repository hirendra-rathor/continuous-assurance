import { areaDisplayLabel } from "../semantic-model/normalization.js";
import {
  element,
  fetchJson,
  plural,
  semanticAreaHref,
  setStatus,
} from "./shell.js";
import { areaIcon, descriptionSummary } from "./icons.js";

const status = document.getElementById("areaCatalogStatus");
const cards = document.getElementById("areaCards");

function metric(text) {
  return element("span", { className: "metric-chip", text });
}

function createAreaCard(area) {
  const stats = area.stats || {};
  const article = element("article", { className: "area-card" });
  article.dataset.areaId = area.id;

  const heading = element("h3");
  const link = element("a", {
    href: area.href || semanticAreaHref(area.id),
    text: areaDisplayLabel(area.label || area.id),
  });
  heading.append(link);
  const description = element("p", {
    text: descriptionSummary(area.description).replace(/^(Domain|Architecture|Subsystem Design|Subsystem Interfaces|State Management) retains /, "$1 describes ")
      || "Topic and section definitions for this area.",
  });
  const metrics = element("div", { className: "metric-row" });
  if (area.version) metrics.append(metric(`Release ${area.version}`));
  metrics.append(metric(plural(stats.facet_kind_count || 0, "topic type")));
  metrics.append(metric(plural(stats.aspect_kind_count || 0, "section type")));
  if (!area.available) metrics.append(metric("Definition unavailable"));

  article.append(areaIcon(area.id, { badge: true }), heading, description, metrics);
  for (const diagnostic of area.diagnostics || []) {
    article.append(element("p", { className: "error-message", text: diagnostic.message }));
  }
  return article;
}

async function loadAreas() {
  try {
    const payload = await fetchJson("/api/design-explorer/semantic-areas");
    const areas = Array.isArray(payload.areas) ? payload.areas : [];
    cards.replaceChildren(...areas.map(createAreaCard));
    if (!areas.length) {
      cards.append(element("div", {
        className: "empty-state wide-empty",
        text: "No semantic areas are configured.",
      }));
    }
    const packageLabel = payload.modeler
      ? `${payload.modeler.id} modeler · revision ${payload.modeler.revision}`
      : "";
    setStatus(status, packageLabel);
    status.hidden = !packageLabel;
  } catch (error) {
    setStatus(status, "Unavailable", "error");
    cards.replaceChildren(element("div", {
      className: "error-message panel-error",
      text: error instanceof Error ? error.message : String(error),
    }));
  }
}

loadAreas();
