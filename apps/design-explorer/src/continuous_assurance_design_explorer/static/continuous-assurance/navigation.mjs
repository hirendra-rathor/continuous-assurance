import { setNavigation } from "/assets/design-explorer/browse-navigation.js";
import { groupPerspectives, overviewHref, hasSystemMap } from "./workspace.mjs";
import { mapHref } from "./routing.mjs";

export function setCorpusNavigation(payload, facetKinds) {
  const perspective = payload.context?.perspective;
  const items = payload.navigation || payload.reading || (perspective ? [{
    ...perspective, ...payload.context,
  }] : []);
  const systems = groupPerspectives(items);
  const selection = payload.workspace;
  const overview = overviewHref(selection);
  const browse = [];
  if (overview) browse.push({ label: "Overview", href: overview, icon: "overview", current: !payload.view });
  if (hasSystemMap(payload)) browse.push({ label: "Design graph", href: mapHref(payload.snapshot_id), icon: "map" });
  const groups = browse.length ? [{ label: "Browse", heading: false, items: browse }] : [];
  for (const group of payload.view ? systems : []) groups.push({
    label: systems.length > 1 ? group.label : "Perspectives",
    items: group.perspectives.map(item => ({
      label: item.label, href: item.href, areaId: item.area_id, current: item.id === perspective?.id,
    })),
  });
  if (facetKinds) groups.push(facetKinds);
  setNavigation({
    label: payload.context?.system?.label || systems[0]?.label || "Explore",
    groups,
    footer: payload.navigation_diagnostics?.length ? "Perspective navigation is incomplete; see the page diagnostics." : undefined,
  });
}
