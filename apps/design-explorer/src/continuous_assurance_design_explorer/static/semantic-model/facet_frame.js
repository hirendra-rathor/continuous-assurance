import { classNames, svgEl } from "./dom.js";
import { truncate } from "./layout_primitives.js";

// Facet headers provide inspection and disclosure independently of child selection.
export function renderFacetFrame(node, point, size, { palette, selected, focused, muted, collapsed, onSelect, onToggle, kicker: kickerText, inspectLabel, headerHeight = 58 }) {
  const group = svgEl("g", {
    class: classNames("facet-frame", selected && "selected", focused && "highlighted", muted && "muted"),
    transform: `translate(${point.x} ${point.y})`,
    "data-facet-id": node.id,
  });
  group.style.setProperty("--node-fill", palette.fill);
  group.style.setProperty("--node-stroke", palette.stroke);
  group.append(svgEl("rect", { width: size.width, height: size.height }));
  const controls = svgEl("g", {
    class: classNames("facet-controls", muted && "muted"),
    transform: `translate(${point.x} ${point.y})`,
  });
  controls.style.setProperty("--node-stroke", palette.stroke);
  const header = svgEl("g", {
    tabindex: "0", role: "button", "aria-label": inspectLabel || `Inspect topic type: ${node.label}`,
    "data-facet-header": node.id,
  });
  header.append(svgEl("rect", { class: "facet-header-hit", width: onToggle ? size.width - 46 : size.width, height: onToggle ? headerHeight : size.height }));
  const kicker = svgEl("text", { class: "node-kicker", x: 14, y: 19 });
  kicker.textContent = truncate(kickerText || `TOPIC TYPE · ${node.details?.aspects?.length || 0} SECTION TYPES`, Math.floor((size.width - (onToggle ? 65 : 28)) / 5.8));
  const label = svgEl("text", { class: "node-title", x: 14, y: 41 });
  label.textContent = truncate(node.label, Math.floor((size.width - (onToggle ? 70 : 28)) / 7.4));
  header.append(kicker, label);
  activate(header, () => onSelect({ type: "node", id: node.id }));
  controls.append(header);
  if (!onToggle) return { background: group, controls };
  const toggle = svgEl("g", {
    role: "button", tabindex: "0", "aria-expanded": String(!collapsed),
    "aria-label": `${collapsed ? "Expand" : "Collapse"} ${node.label}`,
    "data-toggle-facet": node.id, transform: `translate(${size.width - 42} 12)`,
    class: "facet-toggle",
  });
  toggle.append(svgEl("rect", { width: 30, height: 30 }));
  const icon = svgEl("text", { x: 15, y: 21, "text-anchor": "middle" });
  icon.textContent = collapsed ? "+" : "−";
  toggle.append(icon);
  activate(toggle, () => onToggle(node.id));
  controls.append(toggle);
  return { background: group, controls };
}

export function activate(element, action, stopPointer = true) {
  if (stopPointer) element.addEventListener("pointerdown", event => event.stopPropagation());
  element.addEventListener("click", event => { event.stopPropagation(); action(); });
  element.addEventListener("keydown", event => {
    if (event.key === "Enter" || event.key === " ") {
      event.preventDefault(); event.stopPropagation(); action();
    }
  });
}
