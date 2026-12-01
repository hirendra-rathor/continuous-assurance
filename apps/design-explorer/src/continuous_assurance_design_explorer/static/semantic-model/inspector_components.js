import { escapeHtml, paragraph } from "./dom.js";

export function sourceCard(source) {
  const path = source?.path || "";
  const line = source?.line || source?.span?.start?.line;
  if (!path && !line) {
    return `<div class="source-card"><div class="source-location">Source location unavailable</div></div>`;
  }
  const location =
    `${path || "unknown source"}${line ? `:${line}` : ""}`;
  return `<div class="source-card"><div class="source-location">${escapeHtml(location)}</div></div>`;
}

export function renderDiagnostics(diagnostics) {
  if (!diagnostics.length) return "";
  const shown = diagnostics.slice(0, 20);
  return `
    <h3>Definition diagnostics</h3>
    <div class="diagnostics-list">
      ${shown
        .map((diagnostic) => {
          const location = sourceLocation(diagnostic.source || diagnostic.location);
          return `
            <div class="diagnostic-item ${diagnostic.severity === "error" ? "error" : ""}">
              <div><strong>${escapeHtml(diagnostic.code || diagnostic.kind || diagnostic.id || "Diagnostic")}</strong> · ${escapeHtml(diagnostic.message)}</div>
              ${
                diagnostic.detail &&
                diagnostic.detail !== diagnostic.message
                  ? `<div class="diagnostic-detail">${escapeHtml(diagnostic.detail)}</div>`
                  : ""
              }
              ${
                location
                  ? `<div class="diagnostic-provenance">source ${escapeHtml(location)}</div>`
                  : ""
              }
            </div>
          `;
        })
        .join("")}
    </div>
    ${
      diagnostics.length > shown.length
        ? paragraph(
            `${diagnostics.length - shown.length} more diagnostics are omitted from this compact view.`,
          )
        : ""
    }
  `;
}

function sourceLocation(source) {
  if (!source?.path) return "";
  const line = source.line || source.span?.start?.line;
  return `${source.path}${line ? `:${line}` : ""}`;
}
