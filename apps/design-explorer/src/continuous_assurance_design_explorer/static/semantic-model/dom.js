import { classNames } from "/visualizer-core/strings.js";

export { classNames };

export function pill(value, tone = "") {
  if (value === null || value === undefined || value === "") return "";
  return `<span class="pill ${escapeHtml(tone)}">${escapeHtml(value)}</span>`;
}

export function paragraph(value) {
  if (value === null || value === undefined || value === "") return "";
  return `<p>${escapeHtml(value)}</p>`;
}

export function kv(label, value) {
  if (value === null || value === undefined || value === "") return "";
  return `<dl class="kv"><dt>${escapeHtml(label)}</dt><dd>${escapeHtml(value)}</dd></dl>`;
}

export function kvHtml(label, trustedHtml) {
  if (!trustedHtml) return "";
  return `<dl class="kv"><dt>${escapeHtml(label)}</dt><dd>${trustedHtml}</dd></dl>`;
}

export function code(value) {
  return `<code>${escapeHtml(value)}</code>`;
}

export function details(label, content) {
  return `<details><summary>${escapeHtml(label)}</summary>${content}</details>`;
}

export function escapeHtml(value) {
  return String(value ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#039;");
}

export function svgEl(tag, attributes = {}) {
  const element = document.createElementNS(
    "http://www.w3.org/2000/svg",
    tag,
  );
  for (const [name, value] of Object.entries(attributes)) {
    if (value === null || value === undefined || value === false) continue;
    element.setAttribute(name, String(value));
  }
  return element;
}

export function round(value) {
  return Math.round(Number(value) * 10) / 10;
}

export function clamp(value, minimum, maximum) {
  return Math.min(maximum, Math.max(minimum, value));
}
