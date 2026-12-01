// Facet-kind selection and disclosure stay local to the captured Perspective.
import { element } from "../dom.mjs";
import { setCorpusNavigation } from "../navigation.mjs";
import { readScopedState, writeScopedState } from "../state.mjs";
import { inlineFacet } from "./inline-facet.mjs";

export function perspectiveBody(payload, services) {
  const saved = readScopedState("perspective-browser", payload.id);
  const groups = payload.groups;
  let selected = groups.find(group => group.id === saved.group)?.id || groups[0]?.id;
  const expanded = new Set(Array.isArray(saved.expanded) ? saved.expanded : []);
  const entries = new Map();
  const facets = element("section", { id: "perspective-facets" });
  const save = () => writeScopedState("perspective-browser", payload.id, {
    group: selected, expanded: [...expanded],
  });
  const facetEntry = facet => {
    if (!entries.has(facet.id)) entries.set(facet.id, inlineFacet(facet, {
      open: expanded.has(facet.id), services,
      onToggle: open => {
        if (open) expanded.add(facet.id); else expanded.delete(facet.id);
        save();
      },
    }));
    return entries.get(facet.id).element;
  };
  const renderGroup = () => {
    const group = groups.find(item => item.id === selected);
    facets.replaceChildren();
    if (!group) {
      facets.append(element("p", { text: "This perspective has no topics." }));
      setCorpusNavigation(payload);
      return;
    }
    facets.append(
      element("section", { className: "ca-reading-kind", dataset: { facetKind: group.id } },
        element("div", { className: "ca-facet-group-heading" },
          element("h2", { text: group.label }),
          element("span", { text: `${group.facets.length} topic${group.facets.length === 1 ? "" : "s"}` })),
        element("p", { className: "ca-hero-copy", text: "Select a topic title to read its content here." }),
        element("ul", { className: "ca-reading-facets" }, group.facets.map(facetEntry))));
    setCorpusNavigation(payload, { label: "Topic types", items: groups.map(item => ({
      id: item.id, label: item.label, count: item.facets.length, current: item.id === selected,
      onSelect: () => selectGroup(item.id),
    })) });
  };
  const selectGroup = id => {
    selected = id;
    renderGroup();
    save();
    for (const entry of entries.values()) entry.loadIfOpen();
    const heading = facets.querySelector("h2");
    heading?.setAttribute("tabindex", "-1");
    heading?.focus({ preventScroll: true });
    heading?.scrollIntoView({ block: "nearest" });
  };
  renderGroup();
  for (const entry of entries.values()) entry.loadIfOpen();
  return facets;
}
