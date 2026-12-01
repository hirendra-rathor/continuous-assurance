import { sessionFetch } from "./session.mjs";
import { installBrowseNavigation, writeThemeLocation } from "/assets/design-explorer/theme-shell.js";
import { setDocumentTitle, showWorkspaceName } from "/assets/design-explorer/shell.js";
import { singleSystemLabel } from "./workspace.mjs";
import { actionLink, breadcrumbs } from "./components.mjs";
import { button, element } from "./dom.mjs";
import {
  ContinuousAssuranceApiError,
  apiHrefForRoute,
  apiHrefWithCursor,
  fetchContinuousAssurance,
  payloadMatchesRoute,
  routeForLocation,
} from "./routing.mjs";
import {
  adoptSnapshot,
  clearPresentationState,
} from "./state.mjs";
import { renderSnapshot, renderSnapshotProgress } from "./views/snapshot.mjs";
import { renderReading } from "./views/reading.mjs";
import { renderSystemMap } from "./map/view.mjs";

const app = document.getElementById("continuousAssuranceApp");

function systemAppHref() { return "/"; }

function currentHref() {
  return `${window.location.pathname}${window.location.search}${window.location.hash}`;
}

function recoverToSystem() {
  clearPresentationState();
  const href = "/?recovered=1";
  writeThemeLocation("continuous-assurance", href);
  window.location.replace(href);
}

function handleApiError(error) {
  if (!(error instanceof ContinuousAssuranceApiError)) return false;
  if (error.code === "snapshot-unavailable" && routeForLocation(window.location)?.id !== "system") {
    recoverToSystem();
    return true;
  }
  return false;
}

function renderApiError(error) {
  writeThemeLocation("continuous-assurance", systemAppHref());
  setDocumentTitle("System model could not be loaded");
  app.replaceChildren(
    breadcrumbs([
      { label: "Overview", href: "/" },
      { label: "Design graph", current: true },
    ]),
    element("section", {
      className: "ca-transport-failure",
      attrs: { role: "alert" },
    },
    element("div", { className: "ca-kicker", text: "Request failure" }),
    element("h1", { text: "System model could not be loaded" }),
    element("p", { className: "ca-hero-copy", text: error.message }),
    element("p", {
      text: "Check the diagnostic for this source. For Git, create or associate its model, then restart Design Explorer. For a source outside Git, restart with --model-directory pointing to its model.",
    }),
    element("div", { className: "ca-error-actions" },
      button(error.code === "snapshot-load-failed" ? "Reload model" : "Retry request", { className: "ca-action-link" }),
      actionLink("Open system overview", "/", {
        secondary: true,
      }),
    ),
    ),
  );
  app.querySelector("button")?.addEventListener(
    "click",
    async (event) => {
      if (error.code === "snapshot-load-failed") {
        event.currentTarget.disabled = true;
        try {
          const response = await sessionFetch("/api/design-explorer/reload", {
            method: "POST", headers: { "Content-Type": "application/json" }, body: "{}",
          });
          if (!response.ok) throw new Error((await response.json()).error.message);
        } catch (failure) {
          renderApiError(new ContinuousAssuranceApiError({ code: error.code, message: failure.message }));
          return;
        }
      }
      window.location.reload();
    },
  );
  app.dataset.view = "request-failure";
  app.dataset.errorCode = error.code || "transport-failure";
  app.setAttribute("aria-busy", "false");
}

function servicesFor(apiHref) {
  return {
    apiHrefWithCursor: (href, cursor) => (
      apiHrefWithCursor(href, cursor, window.location.origin)
    ),
    currentApiHref: apiHref,
    currentHref,
    fetchPage: (href) => fetchContinuousAssurance(href),
    handleApiError,
  };
}

async function start() {
  const route = routeForLocation(window.location);
  if (route?.kinds.includes("continuous-assurance-reading")) {
    app.dataset.designExplorerNavigation = "browse";
    installBrowseNavigation();
  }
  const apiHref = apiHrefForRoute(window.location, route);
  if (!route || !apiHref) {
    renderApiError(new ContinuousAssuranceApiError({
      status: 404,
      code: "resource-not-found",
      message: "This Design Explorer view is not available.",
    }));
    return;
  }

  try {
    if (route.id === "system") renderSnapshotProgress(app);
    const payload = await fetchContinuousAssurance(apiHref);
    if (!payloadMatchesRoute(route, payload)) {
      throw new ContinuousAssuranceApiError({
        status: 500,
        code: "invalid-response",
        message: "The model response does not match this view.",
      });
    }
    const isOverview = payload.kind === "continuous-assurance-snapshot-status";
    const status = isOverview ? payload : await fetchContinuousAssurance("/api/design-explorer/continuous-assurance/system");
    const systemLabel = singleSystemLabel(status.reading || []);
    if (systemLabel !== null) showWorkspaceName(systemLabel);
    if (isOverview) {
      if (payload.snapshot_id) adoptSnapshot(payload.snapshot_id);
      renderSnapshot(app, payload);
      if (new URLSearchParams(window.location.search).has("recovered")) {
        app.prepend(element("p", { attrs: { role: "status" }, text: "That snapshot is no longer active. This overview shows the current model." }));
        history.replaceState(null, "", systemAppHref());
        writeThemeLocation("continuous-assurance", systemAppHref());
      }
      return;
    }

    // Recover if Reload retired the detail page's snapshot while it was loading.
    if (status.snapshot_id !== payload.snapshot_id) {
      recoverToSystem();
      return;
    }

    if (payload.kind === "continuous-assurance-map") {
      adoptSnapshot(payload.snapshot_id);
      renderSystemMap(app, payload, servicesFor(apiHref));
      return;
    }

    if (payload.kind === "continuous-assurance-reading") {
      adoptSnapshot(payload.snapshot_id);
      renderReading(app, payload, servicesFor(apiHref));
      return;
    }
  } catch (error) {
    if (!handleApiError(error)) {
      renderApiError(
        error instanceof ContinuousAssuranceApiError
          ? error
          : new ContinuousAssuranceApiError({
            code: "invalid-response",
            message: "Design Explorer could not display this view.",
          }),
      );
    }
  }
}

start();
