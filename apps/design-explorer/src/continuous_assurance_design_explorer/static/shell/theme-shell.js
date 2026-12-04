import { sessionFetch } from "../continuous-assurance/session.mjs";
import { installNavigation } from "./browse-navigation.js";
import { icon } from "./icons.js";
import { showWorkspaceName } from "./shell.js";

const THEME_STORAGE_PREFIX = "design-explorer.theme.location.";

const THEMES = Object.freeze({
  "continuous-assurance": {
    label: "Explore",
    home: "/",
    restoresLocation: true,
  },
  "semantic-areas": {
    label: "Design vocabulary",
    home: "/semantic-areas/",
  },
});

function themeForPath(pathname) {
  if (
    pathname === "/" ||
    pathname === "/continuous-assurance" ||
    pathname.startsWith("/continuous-assurance/")
  ) {
    return "continuous-assurance";
  }
  if (["/semantic-areas", "/semantic-model"].some(
    path => pathname === path || pathname.startsWith(`${path}/`),
  )) return "semantic-areas";
  return "neutral";
}

function isLocationForTheme(value, theme) {
  if (!value) return false;
  let location;
  try {
    location = new URL(value, window.location.origin);
  } catch {
    return false;
  }
  if (location.origin !== window.location.origin) return false;
  return themeForPath(location.pathname) === theme;
}

function readThemeLocation(theme) {
  if (!THEMES[theme]?.restoresLocation) return THEMES[theme]?.home;
  try {
    const value = window.sessionStorage.getItem(
      `${THEME_STORAGE_PREFIX}${theme}`,
    );
    if (isLocationForTheme(value, theme)) return value;
  } catch {
    // Session restoration is an optional presentation convenience.
  }
  return THEMES[theme].home;
}

function writeThemeLocation(theme, value) {
  if (!THEMES[theme]?.restoresLocation) return;
  if (!isLocationForTheme(value, theme)) return;
  try {
    window.sessionStorage.setItem(
      `${THEME_STORAGE_PREFIX}${theme}`,
      value,
    );
  } catch {
    // Keep navigation usable when storage is blocked or exhausted.
  }
  updateThemeLinks();
}

function currentLocation() {
  return `${window.location.pathname}${window.location.search}${window.location.hash}`;
}

function ensureStylesheet() {
  if (document.querySelector('link[data-design-explorer-theme-styles]')) return;
  const stylesheet = document.createElement("link");
  stylesheet.rel = "stylesheet";
  stylesheet.href = "/assets/design-explorer/theme-shell.css";
  stylesheet.dataset.designExplorerThemeStyles = "true";
  document.head.append(stylesheet);
}

function buildHeader(activeTheme) {
  const header = document.createElement("header");
  header.className = "design-explorer-theme-header";
  header.dataset.designExplorerThemeHeader = "true";

  const inner = document.createElement("div");
  inner.className = "design-explorer-theme-header-inner";

  const brand = document.createElement("a");
  brand.className = "design-explorer-theme-brand";
  brand.href = "/";
  const product = document.createElement("span");
  product.className = "design-explorer-product-name";
  product.textContent = "Continuous Assurance";
  const explorer = document.createElement("span");
  explorer.textContent = "Design Explorer";
  brand.append(product, explorer);
  brand.setAttribute("aria-label", "Continuous Assurance Design Explorer home");

  const identity = document.createElement("div");
  identity.className = "design-explorer-theme-identity";
  const workspace = document.createElement("span");
  workspace.id = "designExplorerWorkspace";
  workspace.hidden = true;
  identity.append(brand, workspace);

  const navigation = document.createElement("nav");
  navigation.className = "design-explorer-theme-switch";
  navigation.setAttribute("aria-label", "Design Explorer sections");

  for (const [theme, definition] of Object.entries(THEMES)) {
    const link = document.createElement("a");
    link.href = readThemeLocation(theme);
    link.dataset.designExplorerThemeLink = theme;
    link.append(icon(theme === "semantic-areas" ? "layers" : "assurance"), document.createTextNode(definition.label));
    if (activeTheme === theme) link.setAttribute("aria-current", "page");
    navigation.append(link);
  }

  const appearance = document.createElement("button");
  appearance.id = "designExplorerAppearance";
  appearance.type = "button";
  appearance.className = "design-explorer-appearance";
  appearance.textContent = "Theme";
  const utilities = document.createElement("div");
  utilities.className = "design-explorer-header-utilities";
  utilities.append(navigation, appearance);
  inner.append(identity, utilities);
  header.append(inner);
  return header;
}

function updateThemeLinks() {
  for (const link of document.querySelectorAll(
    "[data-design-explorer-theme-link]",
  )) {
    const theme = link.dataset.designExplorerThemeLink;
    if (THEMES[theme]) link.href = readThemeLocation(theme);
  }
}

function installCardNavigation() {
  document.addEventListener("click", (event) => {
    if (!(event.target instanceof Element)) return;
    const card = event.target.closest(".design-explorer-clickable-card");
    if (!card) return;
    const interactive = event.target.closest(
      "a, button, input, select, textarea, summary, details",
    );
    if (interactive && card.contains(interactive)) {
      return;
    }
    const action = card.querySelector(".design-explorer-card-action");
    if (action instanceof HTMLAnchorElement) action.click();
  });
}

function installThemeShell() {
  const activeTheme = themeForPath(window.location.pathname);
  document.documentElement.dataset.designExplorerTheme = activeTheme;
  document.body.classList.add("has-design-explorer-theme-header");
  ensureStylesheet();

  if (activeTheme !== "neutral") {
    writeThemeLocation(activeTheme, currentLocation());
  }

  if (!document.querySelector("[data-design-explorer-theme-header]")) {
    const header = buildHeader(activeTheme);
    const skipLink = document.body.querySelector(
      ":scope > .skip-link, :scope > .ca-skip-link",
    );
    if (skipLink) skipLink.after(header);
    else document.body.prepend(header);
  }
  installBrowseNavigation();
  const header = document.querySelector("[data-design-explorer-theme-header]");
  // Layout consumers follow the rendered height, including larger user text.
  // The CSS minimum remains independent so the header can also shrink again.
  const updateHeaderHeight = () => document.documentElement.style.setProperty(
    "--design-explorer-theme-header-height", `${header.getBoundingClientRect().height}px`,
  );
  new ResizeObserver(updateHeaderHeight).observe(header);
  updateHeaderHeight();
  updateThemeLinks();
}

// Page owners opt into browsing; canvas and utility pages keep their own layout.
export function installBrowseNavigation() {
  const header = document.querySelector("[data-design-explorer-theme-header]");
  if (header) installNavigation(header);
}

installThemeShell();
installCardNavigation();

export {
  THEME_STORAGE_PREFIX,
  THEMES,
  isLocationForTheme,
  readThemeLocation,
  themeForPath,
  writeThemeLocation,
};

async function identifyWorkspace() {
  try {
    const response = await sessionFetch("/api/design-explorer/workspace", { cache: "no-store" });
    if (!response.ok) return;
    const workspace = await response.json();
    if (!workspace.source_root) return;
    const context = document.getElementById("designExplorerWorkspace");
    context.title = workspace.source_root;
    // Definition pages can identify the checkout before a model is available.
    if (!context.textContent) {
      showWorkspaceName(workspace.source_root.split(/[\\/]/).filter(Boolean).at(-1) || workspace.source_root);
    }
  } catch { /* Primary views report failures; identity is supplemental here. */ }
}
identifyWorkspace();
