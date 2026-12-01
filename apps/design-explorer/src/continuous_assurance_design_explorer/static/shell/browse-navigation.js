// The shared browsing shell renders navigation supplied by each page's captured data.
// It does not discover corpus meaning or retain selection across snapshots.
import { element } from "./shell.js";
import { areaIcon, icon } from "./icons.js";
import { installPaneDividers } from "./pane-dividers.js";

export function installNavigation(header) {
  const main = document.querySelector('main[data-design-explorer-navigation="browse"]');
  if (!main || document.getElementById("designExplorerNavigation")) return false;
  const layout = element("div", { className: "design-explorer-browse-layout" });
  const sidebar = element("aside", { className: "design-explorer-sidebar", id: "designExplorerNavigation" });
  sidebar.setAttribute("aria-label", "Design Explorer navigation");
  const context = element("div", { className: "design-explorer-navigation-context", id: "designExplorerNavigationContext" });
  sidebar.append(context);
  main.before(layout); layout.append(sidebar, main);
  installPaneDividers(layout, 460, { left: { pane: sidebar, min: 180, max: 400 } });
  document.body.classList.add("has-design-explorer-sidebar");
  const toggle = element("button", { className: "design-explorer-navigation-toggle", type: "button" });
  toggle.append(icon("menu"), document.createTextNode("Navigation"));
  toggle.setAttribute("aria-controls", sidebar.id);
  toggle.setAttribute("aria-expanded", "false");
  const close = () => {
    document.body.classList.remove("design-explorer-navigation-open");
    toggle.setAttribute("aria-expanded", "false");
  };
  toggle.addEventListener("click", () => {
    const open = document.body.classList.toggle("design-explorer-navigation-open");
    toggle.setAttribute("aria-expanded", String(open));
  });
  document.addEventListener("keydown", event => {
    if (event.key === "Escape" && document.body.classList.contains("design-explorer-navigation-open")) {
      event.preventDefault();
      close(); toggle.focus();
    }
  });
  document.addEventListener("pointerdown", event => {
    if (!sidebar.contains(event.target) && !toggle.contains(event.target)) close();
  });
  sidebar.addEventListener("click", event => {
    if (event.target.closest("a, button")) {
      close();
      if (window.matchMedia("(max-width: 760px)").matches
          && (sidebar.contains(document.activeElement) || document.activeElement === document.body)) {
        toggle.focus();
      }
    }
  });
  header.querySelector(".design-explorer-theme-header-inner").append(toggle);
  return true;
}

function navigationItem(item) {
  const control = element(item.onSelect ? "button" : item.href ? "a" : "span", {
    className: "design-explorer-navigation-item", href: item.href, type: item.onSelect ? "button" : undefined,
  });
  if (item.areaId) control.append(areaIcon(item.areaId));
  else if (item.icon) control.append(icon(item.icon));
  control.append(element("span", { text: item.label }));
  if (item.count !== undefined) control.append(element("small", { text: item.count }));
  if (item.id) control.dataset.navigationId = item.id;
  if (item.current) control.setAttribute("aria-current", item.onSelect ? "true" : "page");
  if (item.onSelect) control.addEventListener("click", item.onSelect);
  return control;
}

export function setNavigation({ globalGroup, label, detail, groups = [], footer } = {}) {
  const root = document.getElementById("designExplorerNavigationContext");
  if (!root) return;
  root.replaceChildren();
  if (globalGroup?.items.length) {
    const navigation = element("nav", { className: "design-explorer-global-navigation" });
    navigation.setAttribute("aria-label", globalGroup.label);
    navigation.append(...globalGroup.items.map(navigationItem));
    root.append(navigation);
  }
  if (label) {
    const context = element("div", { className: "design-explorer-selected-context" });
    context.append(element("strong", { text: label }));
    if (detail) context.append(element("small", { text: detail }));
    root.append(context);
  }
  for (const group of groups) {
    const nav = element("nav", { className: "design-explorer-context-navigation" });
    nav.setAttribute("aria-label", group.label);
    if (group.heading !== false) nav.append(element("h2", { text: group.label }));
    nav.append(...group.items.map(navigationItem)); root.append(nav);
  }
  if (footer) root.append(element("div", { className: "design-explorer-navigation-footer", text: footer }));
}
