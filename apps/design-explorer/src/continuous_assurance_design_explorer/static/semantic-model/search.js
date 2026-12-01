import { clamp, escapeHtml } from "./dom.js";
import { truncate } from "./layout.js";
import { isSelectionVisible, searchGraph, visibleModel } from "./model.js";
import { els, state } from "./state.js";

export function installSearchEvents({ onSelect }) {
  els.searchInput.addEventListener("input", () => {
    state.activeSearchIndex = -1;
    renderSearch(onSelect);
  });
  els.searchInput.addEventListener("keydown", (event) => {
    if (event.key === "ArrowDown" && state.searchResults.length) {
      event.preventDefault();
      state.activeSearchIndex = clamp(
        state.activeSearchIndex + 1,
        0,
        state.searchResults.length - 1,
      );
      updateSearchSelection();
    } else if (event.key === "ArrowUp" && state.searchResults.length) {
      event.preventDefault();
      state.activeSearchIndex = clamp(
        state.activeSearchIndex - 1,
        0,
        state.searchResults.length - 1,
      );
      updateSearchSelection();
    } else if (
      event.key === "Enter" &&
      state.activeSearchIndex >= 0
    ) {
      event.preventDefault();
      onSelect(state.searchResults[state.activeSearchIndex]);
    } else if (event.key === "Escape") {
      els.searchInput.value = "";
      hideSearch();
    }
  });
  document.addEventListener("keydown", (event) => {
    const typing =
      event.target instanceof HTMLInputElement ||
      event.target instanceof HTMLTextAreaElement ||
      event.target?.isContentEditable;
    if (event.key === "/" && !typing) {
      event.preventDefault();
      els.searchInput.focus();
    } else if (
      event.key === "Escape" &&
      !els.searchResults.classList.contains("hidden")
    ) {
      els.searchInput.value = "";
      hideSearch();
      els.searchInput.focus();
    }
  });
  document.addEventListener("pointerdown", (event) => {
    if (
      !els.searchResults.contains(event.target) &&
      event.target !== els.searchInput
    ) {
      hideSearch();
    }
  });
}

export function renderSearch(onSelect) {
  const query = els.searchInput.value.trim();
  if (!query || !state.graph) {
    hideSearch();
    return;
  }
  state.searchResults = searchGraph(
    state.graph,
    query,
    state.activeAreas,
  );
  state.activeSearchIndex = clamp(
    state.activeSearchIndex,
    -1,
    state.searchResults.length - 1,
  );
  els.searchResults.replaceChildren();
  const summary = document.createElement("div");
  summary.className = "search-summary";
  summary.textContent = state.searchResults.length
    ? `${state.searchResults.length} deterministic matches · selecting does not change visibility`
    : "No exact textual matches";
  els.searchResults.append(summary);

  const model =
    state.currentModel || visibleModel(state.graph, state);
  state.searchResults.forEach((result, index) => {
    const button = document.createElement("button");
    button.type = "button";
    button.className = "search-row";
    button.setAttribute("role", "option");
    button.setAttribute(
      "aria-selected",
      index === state.activeSearchIndex ? "true" : "false",
    );
    const visible = isSelectionVisible(model, {
      type: result.type,
      id: result.id,
    });
    const kindLabel =
      result.type === "node"
        ? result.kind_label || "definition"
        : result.type;
    button.setAttribute(
      "aria-label",
      `${kindLabel} ${result.title}` +
        `${result.subtitle ? `, ${result.subtitle}` : ""}, ` +
        `${visible ? "on canvas" : "inspect only"}`,
    );
    button.innerHTML = `
      <span class="search-kind">${escapeHtml(kindLabel)}</span>
      <span class="search-copy">
        <span class="search-title">${escapeHtml(result.title)}</span>
        <span class="search-subtitle">${escapeHtml(truncate(result.subtitle, 100))}</span>
      </span>
      <span class="search-visibility">${visible ? "on canvas" : "inspect"}</span>
    `;
    button.addEventListener("mouseenter", () => {
      state.activeSearchIndex = index;
      updateSearchSelection();
    });
    button.addEventListener("click", () => onSelect(result));
    els.searchResults.append(button);
  });
  els.searchResults.classList.remove("hidden");
  els.searchInput.setAttribute("aria-expanded", "true");
}

export function hideSearch() {
  state.searchResults = [];
  state.activeSearchIndex = -1;
  els.searchResults.classList.add("hidden");
  els.searchResults.replaceChildren();
  els.searchInput.setAttribute("aria-expanded", "false");
}

function updateSearchSelection() {
  const rows = [...els.searchResults.querySelectorAll(".search-row")];
  rows.forEach((row, index) => {
    row.setAttribute(
      "aria-selected",
      index === state.activeSearchIndex ? "true" : "false",
    );
  });
  rows[state.activeSearchIndex]?.scrollIntoView({ block: "nearest" });
}
