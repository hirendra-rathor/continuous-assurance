import { areaDisplayLabel } from "../semantic-model/normalization.js";
// The area reader offers direct navigation to sibling definitions.
import { setNavigation } from "./browse-navigation.js";
import { semanticAreaHref } from "./shell.js";

export function setAreaNavigation(areas, currentId) {
  setNavigation({ groups: [{ label: "Area definitions", items: areas.map(area => ({
    label: areaDisplayLabel(area.label || area.id), areaId: area.id,
    href: area.href || semanticAreaHref(area.id), current: area.id === currentId,
  })) }] });
}
