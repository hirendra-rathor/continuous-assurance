import { sessionFetch } from "../continuous-assurance/session.mjs";
let pageTitle;

function updateDocumentTitle() {
  pageTitle ??= document.title;
  const name = document.getElementById("designExplorerWorkspace")?.textContent;
  document.title = name ? `${name} · ${pageTitle}` : pageTitle;
}

export function setDocumentTitle(title) {
  pageTitle = title ? `${title} · Design Explorer` : "Design Explorer";
  updateDocumentTitle();
}

export function showWorkspaceName(name) {
  const context = document.getElementById("designExplorerWorkspace");
  context.textContent = name;
  updateDocumentTitle();
}

export async function fetchJson(path) {
  const response = await sessionFetch(path, {
    headers: { Accept: "application/json" },
  });
  let payload;
  try {
    payload = await response.json();
  } catch {
    payload = {};
  }
  if (!response.ok) {
    throw new Error(payload.error || response.statusText);
  }
  return payload;
}

export function element(tagName, options = {}) {
  const node = document.createElement(tagName);
  if (options.className) node.className = options.className;
  if (options.text !== undefined) node.textContent = String(options.text);
  if (options.id) node.id = options.id;
  if (options.href) node.href = options.href;
  if (options.type) node.type = options.type;
  return node;
}

export function plural(count, singular, pluralForm = `${singular}s`) {
  return `${count} ${count === 1 ? singular : pluralForm}`;
}

export function semanticAreaHref(areaId, view = "") {
  const base = `/semantic-areas/${encodeURIComponent(areaId)}/`;
  return view ? `${base}?view=${encodeURIComponent(view)}` : base;
}

export function semanticAreaExplorerHref(areaId = "") {
  return areaId
    ? `/semantic-areas/explorer/?area=${encodeURIComponent(areaId)}`
    : "/semantic-areas/explorer/";
}

export function setStatus(node, text, state = "ready") {
  node.className = `status ${state}`;
  node.textContent = text;
}

export function semanticAreaIdentityFromPath() {
  const queryIdentity = new URLSearchParams(window.location.search).get("area");
  if (queryIdentity) return queryIdentity;
  const segments = window.location.pathname.split("/").filter(Boolean);
  const areasIndex = segments.indexOf("semantic-areas");
  if (areasIndex >= 0 && segments[areasIndex + 1]) {
    const candidate = decodeURIComponent(segments[areasIndex + 1]);
    return candidate === "explorer" ? "" : candidate;
  }
  return "";
}
