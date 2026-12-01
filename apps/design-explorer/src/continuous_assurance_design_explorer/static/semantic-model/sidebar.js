import { classNames } from "./dom.js";
import {
  areaDefinitionCount,
  areaRelationshipCount,
  diagnosticCountsByArea,
} from "./metrics.js";
import { areaPalette } from "./model.js";
import { els, state } from "./state.js";

export function setAreaActive(id, active) {
  if (!id) return;
  if (active) state.activeAreas.add(id);
  else state.activeAreas.delete(id);
}

export function renderSidebar({ onChange }) {
  els.areasList.replaceChildren();
  const diagnosticsByArea = diagnosticCountsByArea(state.graph);
  state.graph.areas.forEach((area, index) => {
    const palette = areaPalette(index, area.id);
    const row = document.createElement("div");
    row.className = classNames(
      "area-row",
      state.activeAreas.has(area.id) && "active",
      state.selected?.type === "area" &&
        state.selected.id === area.id &&
        "selected",
    );
    row.dataset.areaId = area.id;
    row.style.setProperty("--area-fill", palette.fill);
    row.style.setProperty("--area-stroke", palette.stroke);
    row.tabIndex = 0;
    row.setAttribute("role", "button");
    row.setAttribute("aria-label", `Inspect ${area.label}`);

    const checkbox = document.createElement("input");
    checkbox.type = "checkbox";
    checkbox.checked = state.activeAreas.has(area.id);
    checkbox.setAttribute("aria-label", `Show ${area.label}`);
    checkbox.addEventListener("click", (event) => {
      event.stopPropagation();
    });
    checkbox.addEventListener("change", (event) => {
      event.stopPropagation();
      setAreaActive(area.id, checkbox.checked);
      state.selected = { type: "area", id: area.id };
      onChange({ fit: true, relayout: true });
    });

    const mark = document.createElement("span");
    mark.className = "area-mark";
    mark.setAttribute("aria-hidden", "true");
    const copy = document.createElement("span");
    copy.className = "area-copy";
    const title = document.createElement("span");
    title.className = "area-title";
    title.textContent = area.label;
    const meta = document.createElement("span");
    meta.className = "area-meta";
    meta.textContent = area.stats?.facet_kind_count !== undefined
      ? `${area.version || "Unavailable"} · ${area.stats.facet_kind_count} Facet kinds · ${area.stats.aspect_kind_count} Aspect kinds`
      : `${areaDefinitionCount(state.graph, area.id)} definitions · ${areaRelationshipCount(state.graph, area.id)} links`;
    copy.append(title, meta);

    const count =
      diagnosticsByArea.get(area.id) || area.diagnostic_count || 0;
    const diagnostic = document.createElement("span");
    if (count) {
      diagnostic.className = "diagnostic-dot";
      diagnostic.textContent = String(count);
      diagnostic.title = `${count} definition diagnostic${count === 1 ? "" : "s"}`;
    }
    row.append(checkbox, mark, copy, diagnostic);
    row.addEventListener("click", () => {
      state.selected = { type: "area", id: area.id };
      onChange();
    });
    row.addEventListener("keydown", (event) => {
      if (event.key === "Enter" || event.key === " ") {
        event.preventDefault();
        state.selected = { type: "area", id: area.id };
        onChange();
      }
    });
    els.areasList.append(row);
  });
  els.areaSelectionCount.textContent =
    `${state.activeAreas.size}/${state.graph.areas.length}`;
}
