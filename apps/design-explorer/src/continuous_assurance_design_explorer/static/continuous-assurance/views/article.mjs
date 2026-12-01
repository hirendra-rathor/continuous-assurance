// Render server-sanitized captured content for standalone and inline readers.
import { element } from "../dom.mjs";
import { mapHref } from "../routing.mjs";
import { annotateEvidence } from "./evidence.mjs";

export function articleContent(payload, title) {
  const content = element("article", { className: "ca-aspect-content ca-source-document-content" });
  content.innerHTML = payload.article.html;
  if (payload.view === 'facet') {
    for (const heading of content.querySelectorAll(':scope > h2[id]')) {
      if (heading.textContent.trim().toLowerCase() !== 'relationships') continue;
      let next = heading.nextElementSibling;
      while (next && !next.matches('h1, h2')) {
        const current = next; next = next.nextElementSibling; current.remove();
      }
      heading.replaceWith(element("p", { id: heading.id, className: "ca-relationship-location",
        dataset: { fragmentReveal: "" }, attrs: { hidden: "" } },
        element("a", { href: mapHref(payload.snapshot_id, payload.id), text: "Show relationships in the design graph" })));
    }
  }
  annotateEvidence(content);
  for (const pre of content.querySelectorAll("pre")) {
    if (!pre.textContent.trim()) pre.remove();
  }
  const first = content.querySelector("h1");
  let titleAnchor = null;
  if (title && first?.textContent === payload.label) {
    titleAnchor = first.id;
    title.id = first.id;
    first.remove();
  }
  return { content, titleAnchor };
}
