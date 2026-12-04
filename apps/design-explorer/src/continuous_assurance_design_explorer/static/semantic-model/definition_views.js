import { details, escapeHtml, kv, paragraph } from "./dom.js";

export function definitionLink(areaId, id, label, interactive = false) {
  return interactive
    ? `<button type="button" class="button definition-link" data-select-node="${escapeHtml(id)}">${escapeHtml(label)}</button>`
    : `<a href="/semantic-areas/explorer/?area=${encodeURIComponent(areaId)}&node=${encodeURIComponent(id)}" target="_blank" rel="noopener noreferrer">${escapeHtml(label)}</a>`;
}

export function renderPredicateConstraints(predicate) {
  return `${kv("Outgoing count", predicate.outgoing_count)}
    ${kv("Cross-Perspective claims", predicate.cross_perspective ? "Allowed" : "Not allowed")}
    ${kv("Cross-repository claims", predicate.cross_repository ? "Allowed" : "Not allowed")}
    ${kv("Cycles", predicate.cycles)}`;
}

export function renderFields(fields) {
  if (!fields?.length) return paragraph("No structured fields are declared.");
  return `<div class="definition-field-structure">
    <div class="definition-field-controls" role="group" aria-label="Field expansion">
      <button type="button" data-field-expansion="expand">Expand all</button>
      <button type="button" data-field-expansion="collapse">Collapse all</button>
    </div>
    ${renderFieldList(fields)}
  </div>`;
}

export function installFieldControls(container) {
  for (const button of container.querySelectorAll("[data-field-expansion]")) {
    button.addEventListener("click", () => {
      const structure = button.closest(".definition-field-structure");
      for (const field of structure.querySelectorAll("details")) {
        field.open = button.dataset.fieldExpansion === "expand";
      }
    });
  }
}

function fieldAttributes(field) {
  const type = field.content_type && !(field.content_type === "records" && field.columns?.length)
    ? `${field.type} of ${field.content_type}` : field.type;
  return escapeHtml([type, field.required ? "required" : "optional"].join(", "));
}

function fieldConstraints(field) {
  const description = field.description?.trim();
  return `${description && ![field.label, field.name].includes(description) ? paragraph(description) : ""}
    ${field.minimum ? kv("Minimum entries", field.minimum) : ""}
    ${kv("Reference target", field.target)}
    ${field.values?.length ? kv("Permitted values", field.values.join(", ")) : ""}`;
}

function renderColumns(field) {
  return `<div class="definition-table-scroll"><table class="definition-table" aria-label="${escapeHtml(field.label)} column requirements">
    <thead><tr>${field.columns.map(column => `<th scope="col">${escapeHtml(column.label)}</th>`).join("")}</tr></thead>
    <tbody><tr>${field.columns.map(column => `<td><span class="definition-field-attributes">${fieldAttributes(column)}</span>${fieldConstraints(column)}</td>`).join("")}</tr></tbody>
  </table></div>`;
}

function renderFieldList(fields) {
  return `<ul class="definition-fields">${fields.map(field => `<li>
    <details>
      <summary><strong>${escapeHtml(field.label)}</strong> <span class="definition-field-attributes">${fieldAttributes(field)}</span></summary>
      ${fieldConstraints(field)}
      ${field.columns?.length ? renderColumns(field) : ""}
      ${field.fields?.length ? renderFieldList(field.fields) : ""}
    </details>
  </li>`).join("")}</ul>`;
}

export function renderAreaDefinition(definition, { interactive = false, showKinds = true, discloseSections = false } = {}) {
  if (!definition) return paragraph("This definition is unavailable. Review the source diagnostics.");
  const questions = definition.competency_questions.map(question => `<li>
    <strong>${escapeHtml(question.question)}</strong>
    ${paragraph(question.answering_concepts)}
  </li>`).join("");
  const dependencies = definition.dependencies.length
    ? `<ul>${definition.dependencies.map(dependency => `<li>
        ${definitionLink(dependency.target, dependency.target, `${dependency.target} ${dependency.accepts}`, interactive)}
      </li>`).join("")}</ul>`
    : paragraph("This area declares no upstream dependencies.");
  const kinds = showKinds ? `<h3>Topic and section types</h3>${definition.facet_kinds.map(facet => details(
    facet.label,
    `<h4>${escapeHtml(facet.label)}</h4>
     ${paragraph(facet.concern)}${paragraph(facet.boundary)}
     <ul>${facet.aspects.map(aspect => `<li>
       <h5>${escapeHtml(aspect.label)}</h5>
       ${paragraph(aspect.meaning)}${kv("Multiplicity", aspect.multiplicity)}
       ${details("Field structure", renderFields(aspect.fields))}
     </li>`).join("")}</ul>`,
  )).join("")}` : "";
  const section = (title, content) => discloseSections
    ? details(title, content) : `<h3>${title}</h3>${content}`;
  return `<div class="definition-content">
    ${kv("Area identity", definition.id)}${kv("Release", definition.version)}
    <h3>Purpose and scope</h3>${paragraph(definition.purpose)}
    ${section("Competency questions", `<ol>${questions}</ol>`)}
    ${section("Governing dependencies", dependencies)}
    ${kinds}
    ${section("Source explanations", definition.explanations.map(explanation => details(
      explanation.source.path.endsWith("semantic-model.md") ? "Semantic Model" : "Representation Profile",
      `<pre>${escapeHtml(explanation.markdown)}</pre>`,
    )).join(""))}
  </div>`;
}
