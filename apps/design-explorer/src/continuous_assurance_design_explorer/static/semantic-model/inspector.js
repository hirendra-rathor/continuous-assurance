import { code, escapeHtml, kv, paragraph } from "./dom.js";
import { renderDiagnostics, sourceCard } from "./inspector_components.js";
import { definitionLink, installFieldControls, renderAreaDefinition, renderFields, renderPredicateConstraints } from "./definition_views.js";
import { nodeTypeLabel } from "./labels.js";
import { diagnosticsForArea } from "./metrics.js";
import { els, state } from "./state.js";
import { aspectOwners, selectedEdge } from "./projection.js";

export function renderInspector(model, { onChange = () => {} } = {}) {
  const selection = state.selected;
  const node = selection?.type === "node" ? state.indexes.nodes.get(selection.id) : null;
  const areaId = selection?.type === "area" ? selection.id : node?.kind === "semantic-area" ? node.id : null;
  const area = areaId ? state.indexes.areas.get(areaId) : null;
  const edge = selectedEdge(state.graph, model, selection);
  if (area) renderArea(area);
  else if (node) renderNode(node);
  else if (edge) renderEdge(edge);
  else renderOverview();
  installActions(onChange);
}

function header(kicker, title) {
  return `<div class="inspector-header"><div class="inspector-kicker">${escapeHtml(kicker)}</div><h2>${escapeHtml(title)}</h2></div>`;
}

function renderOverview() {
  els.inspector.innerHTML = paragraph("Select a definition or relationship to see its details.")
    + renderDiagnostics(state.graph.diagnostics);
}

function renderArea(area) {
  els.inspector.innerHTML = `${header("Semantic area", area.label)}
    ${renderDiagnostics(diagnosticsForArea(state.graph, area.id))}
    ${renderAreaDefinition(area.definition, { interactive: true })}`;
}

function renderNode(node) {
  const data = node.details || {};
  const area = state.indexes.areas.get(node.area_id);
  els.inspector.innerHTML = `${header(nodeTypeLabel(node), node.label)}
    ${code(node.id)}${area ? kv("Governing area release", [area.label, area.version].filter(Boolean).join(" ")) : kv("Area definition", "Unavailable in this view")}
    ${paragraph(node.definition)}${sourceCard(node.source)}
    ${node.kind === "facet-kind" ? `
      <button type="button" class="button" data-toggle-facet="${escapeHtml(node.id)}">${state.collapsedFacets.has(node.id) ? "Expand" : "Collapse"} sections</button>
      <h3>Topic scope</h3>${paragraph(data.boundary)}
      <h3>Section types</h3><ul>${(data.aspects || []).map(aspect => `<li>
        ${definitionLink(node.area_id, aspect.id, aspect.label, true)}
      </li>`).join("")}</ul>` : node.kind === "aspect-kind" ? `
      ${kv("Multiplicity", data.multiplicity)}
      ${kv("Required by the profile", data.required ? "Yes" : "No")}
      ${kv("Empty evidence permitted", data.allow_empty_evidence ? "Yes" : "No")}
      <h3>Field structure</h3>${renderFields(data.fields)}` : ""}
    ${area ? `<h3>Area explanation</h3>${definitionLink(node.area_id, node.area_id, area.label, true)}` : ""}`;
}

function renderEdge(edge) {
  if (edge.derived) {
    const originals = edge.original_edge_ids.map(id => state.indexes.edges.get(id));
    els.inspector.innerHTML = `${header("Derived connection", edge.predicate_label)}
      ${paragraph("This summary connects topic types through their hidden sections. Expand a relationship below to see which sections it connects.")}
      <ul>${originals.map(original => `<li><button type="button" class="link-button" data-expand-edge="${escapeHtml(original.id)}">${escapeHtml(original.source_id)} → ${escapeHtml(original.predicate_label)} → ${escapeHtml(original.target_id)}</button></li>`).join("")}</ul>`;
    return;
  }
  const data = edge.details || {};
  const isPredicate = edge.category === "predicate-definition";
  els.inspector.innerHTML = `${header(isPredicate ? "Relationship definition" : "Definition link", edge.predicate_label)}
    ${code(edge.relationship_id)}${paragraph(edge.meaning)}
    ${isPredicate ? paragraph("This definition describes a relationship that topics or sections can have in a design graph.") : ""}
    <h3>${isPredicate ? "Endpoint kinds" : "Linked definitions"}</h3>
    ${[edge.source_id, edge.target_id].map(id => {
      const endpoint = state.indexes.nodes.get(id);
      if (!endpoint) return code(id);
      return definitionLink(endpoint.area_id, id, `${nodeTypeLabel(endpoint)}: ${endpoint.label}`, true);
    }).join(" ")}
    ${isPredicate ? renderPredicateConstraints(data) : ""}
    ${sourceCard(edge.source)}`;
}

function installActions(onChange) {
  installFieldControls(els.inspector);
  for (const button of els.inspector.querySelectorAll("[data-toggle-facet], [data-expand-edge]")) {
    button.addEventListener("click", () => {
      if (button.dataset.toggleFacet) {
        const id = button.dataset.toggleFacet;
        if (state.collapsedFacets.has(id)) state.collapsedFacets.delete(id);
        else state.collapsedFacets.add(id);
      } else {
        const edge = state.indexes.edges.get(button.dataset.expandEdge);
        const owners = aspectOwners(state.graph);
        state.collapsedFacets.delete(owners.get(edge.source_id));
        state.collapsedFacets.delete(owners.get(edge.target_id));
        state.selected = { type: "edge", id: edge.id };
      }
      onChange();
    });
  }
  for (const button of els.inspector.querySelectorAll("[data-select-node]")) {
    button.addEventListener("click", () => {
      const node = state.indexes.nodes.get(button.dataset.selectNode);
      if (!node) return;
      if (node.area_id) state.activeAreas.add(node.area_id);
      state.collapsedFacets.delete(aspectOwners(state.graph).get(node.id));
      state.selected = { type: "node", id: node.id };
      onChange();
    });
  }
}
