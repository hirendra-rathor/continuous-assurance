export function renderSearchResults(container, results, options = {}) {
  container.replaceChildren();
  container.setAttribute("role", "listbox");
  if (
    !container.getAttribute("aria-label")
    && !container.getAttribute("aria-labelledby")
  ) {
    container.setAttribute("aria-label", "Search results");
  }
  const rows = [];
  for (const result of results) {
    const row = document.createElement("div");
    row.className = options.rowClass?.(result) || "search-row";
    row.dataset.resultType = result.type;
    row.dataset.resultId = result.id;
    row.setAttribute("role", "option");
    row.tabIndex = rows.length === 0 ? 0 : -1;
    const title = document.createElement("div");
    title.className = "row-title";
    const prefix = options.renderTitlePrefix?.(result);
    if (prefix) title.append(prefix);
    title.append(document.createTextNode(String(result.label ?? "")));
    const subtitle = document.createElement("div");
    subtitle.className = "row-subtitle";
    subtitle.textContent = String(result.detail ?? "");
    row.append(title, subtitle);
    const select = () => options.onSelect?.(result);
    row.addEventListener("click", select);
    row.addEventListener("keydown", (event) => {
      if (event.key === "ArrowDown" || event.key === "ArrowUp") {
        event.preventDefault();
        moveOptionFocus(rows, row, event.key === "ArrowDown" ? 1 : -1);
        return;
      }
      if (event.key === "Enter" || event.key === " ") {
        event.preventDefault();
        select();
      }
    });
    row.addEventListener("focus", () => setRovingTabStop(rows, row));
    rows.push(row);
    container.append(row);
  }
  container.classList.toggle("hidden", results.length === 0);
}

export function hideSearchResults(container) {
  container.classList.add("hidden");
  container.replaceChildren();
}

export function clearSearch(input, results) {
  input.value = "";
  hideSearchResults(results);
}

function moveOptionFocus(rows, current, offset) {
  const currentIndex = rows.indexOf(current);
  if (currentIndex < 0 || rows.length === 0) return;
  const nextIndex = (currentIndex + offset + rows.length) % rows.length;
  setRovingTabStop(rows, rows[nextIndex]);
  rows[nextIndex].focus();
}

function setRovingTabStop(rows, activeRow) {
  for (const row of rows) {
    row.tabIndex = row === activeRow ? 0 : -1;
  }
}
