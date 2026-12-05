import { setNavigation } from "/assets/design-explorer/browse-navigation.js";
import { overviewHref, hasSystemMap } from "./workspace.mjs";
import { mapHref } from "./routing.mjs";

export function setCorpusNavigation(payload, facetKinds) {
  const perspective = payload.context?.perspective;
  const items = payload.navigation || payload.reading || (perspective ? [{
    ...perspective, ...payload.context,
  }] : []);
  const selection = payload.workspace;
  const overview = overviewHref(selection);
  const browse = [];
  if (overview) browse.push({ label: "Overview", href: overview, icon: "overview", current: !payload.view });
  if (hasSystemMap(payload)) browse.push({ label: "Design graph", href: mapHref(payload.snapshot_id), icon: "map" });
  const groups = browse.length ? [{ label: "Browse", heading: false, items: browse }] : [];
  if (payload.view && items.length) groups.push({
    label: "Perspectives",
    items: items.map(item => ({
      label: item.label, href: item.href, areaId: item.area_id, current: item.id === perspective?.id,
    })),
  });
  if (facetKinds) groups.push(facetKinds);
  setNavigation({
    label: payload.context?.system?.label || items[0]?.system?.label || "Explore",
    groups,
    footer: payload.navigation_diagnostics?.length ? "Perspective navigation is incomplete; see the page diagnostics." : undefined,
  });
}
