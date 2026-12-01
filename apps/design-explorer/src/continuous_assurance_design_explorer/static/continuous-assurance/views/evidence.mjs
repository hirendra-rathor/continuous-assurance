// Present recorded file locators without interpreting URIs or reading source files.
import { button, element } from "../dom.mjs";

export function sourceLabel(source, peers = []) {
  const parts = source.path.split("/");
  const others = peers.filter(other => other.path !== source.path);
  let size = 1;
  while (size < parts.length && others.some(other => other.path.split("/").slice(-size).join("/") === parts.slice(-size).join("/"))) size++;
  const path = parts.slice(-size).join("/");
  return peers.some(other => other.path === source.path && other.repository !== source.repository)
    ? `${source.repository} · ${path}` : path;
}

export function sourceReference(source, peers = []) {
  if (source?.source !== "local-files" || !source.path) return null;
  const label = sourceLabel(source, peers);
  const lines = source.lines;
  const range = lines ? (lines.start === lines.end ? `line ${lines.start}` : `lines ${lines.start}–${lines.end}`) : "";
  const toggle = button("", { className: "ca-evidence-source-toggle", attrs: {
    "aria-expanded": "false", "aria-label": `Source path for ${label}${range ? `, ${range}` : ""}`,
  } });
  toggle.append(element("code", { text: label }));
  if (range) toggle.append(element("span", { text: ` · ${range}` }));
  const path = element("span", { className: "ca-evidence-source-path", attrs: { hidden: "" } },
    element("span", { text: `${source.repository} · ` }), element("code", { text: source.path }));
  toggle.addEventListener("click", () => {
    path.hidden = !path.hidden;
    toggle.setAttribute("aria-expanded", String(!path.hidden));
  });
  return element("span", { className: "ca-evidence-source" }, toggle, path);
}

export function annotateEvidence(content) {
  const links = [...content.querySelectorAll("a[data-source-reference]")].map(link => ({
    link, source: JSON.parse(link.dataset.sourceReference),
    standalone: link.closest("p, li, td, th")?.textContent.trim() === link.textContent.trim(),
  }));
  const peers = links.map(item => item.source);
  for (const { link, source, standalone } of links) {
    const reference = sourceReference(source, peers);
    if (reference) {
      if (!standalone) reference.classList.add("ca-evidence-source-inline");
      link.after(reference);
    }
  }
}
