import { areaPalette } from "../semantic-model/palette.js";

// Shared presentation symbols; unknown areas keep a neutral, labeled icon.
const paths = {
  layers: ["m12 3 9 5-9 5-9-5 9-5Z", "m3 12 9 5 9-5", "m3 16 9 5 9-5"],
  repository: ["M4 4h7l2 3h7v13H4Z", "M8 11v5m8-5v5M8 13h8"],
  compass: ["M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18Z", "m16 8-3 5-5 3 3-5 5-3Z"],
  network: ["M9 3h6v5H9Z", "M3 16h6v5H3Zm12 0h6v5h-6Z", "M12 8v4H6v4m6-4h6v4"],
  database: ["M4 6c0-4 16-4 16 0s-16 4-16 0Z", "M4 6v12c0 4 16 4 16 0V6", "M4 12c0 4 16 4 16 0"],
  plug: ["M8 3v5m8-5v5M6 8h12v3a6 6 0 0 1-12 0V8Zm6 9v4"],
  blocks: ["M3 3h7v7H3Zm11 0h7v7h-7ZM3 14h7v7H3Zm11 0h7v7h-7Z"],
  shield: ["m12 3 8 3v6c0 5-8 9-8 9s-8-4-8-9V6l8-3Z", "m8 12 3 3 5-6"],
  map: ["m3 5 6-2 6 2 6-2v16l-6 2-6-2-6 2V5Zm6-2v16m6-14v16"],
  overview: ["M3 4h18v16H3Z", "M3 9h18M10 9v11M14 13h3m-3 3h3"],
  assurance: ["M3 12a9 9 0 1 1 3 7", "M3 16v3h3", "m8 12 3 3 5-6"],
  branch: ["M6 3v14a3 3 0 1 0 0 4 3 3 0 0 0 0-4", "M6 13h5a7 7 0 0 0 7-7", "M18 2a2 2 0 1 0 0 4 2 2 0 0 0 0-4Z"],
  file: ["M5 3h9l5 5v13H5V3Zm9 0v5h5M8 12h8M8 16h6"],
  chevron: ["m9 5 7 7-7 7"],
  menu: ["M4 6h16M4 12h16M4 18h16"],
};

const areaSymbols = {
  "area:domain": "compass",
  "area:architecture": "network",
  "area:state-management": "database",
  "area:subsystem-interfaces": "plug",
  "area:subsystem-design": "blocks",
  "area:verification": "shield",
};

export function icon(name) {
  const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  for (const [key, value] of Object.entries({ viewBox: "0 0 24 24", width: 18, height: 18,
    fill: "none", stroke: "currentColor", "stroke-width": 1.6, "stroke-linecap": "round",
    "stroke-linejoin": "round", "aria-hidden": "true", focusable: "false" })) svg.setAttribute(key, value);
  svg.classList.add("design-explorer-icon");
  for (const d of paths[name] || paths.layers) {
    const path = document.createElementNS(svg.namespaceURI, "path");
    path.setAttribute("d", d); svg.append(path);
  }
  return svg;
}

export function areaIcon(id, { badge = false } = {}) {
  const name = areaSymbols[id] || "layers";
  if (!badge) return icon(name);
  const span = document.createElement("span");
  span.className = "design-explorer-area-icon";
  if (areaSymbols[id]) {
    const palette = areaPalette(0, id);
    span.style.setProperty("--area-stroke", palette.stroke);
    span.style.setProperty("--area-fill", palette.fill);
  }
  span.append(icon(name));
  return span;
}

export function areaDisplayLabel(label) {
  return label.replace(/ Semantic Model$/, "");
}

export function descriptionSummary(description = "") {
  const text = description.trim().replace(/\s+/g, " ");
  const sentences = new Intl.Segmenter("en", { granularity: "sentence" }).segment(text);
  return sentences[Symbol.iterator]().next().value?.segment.trim() || "";
}
