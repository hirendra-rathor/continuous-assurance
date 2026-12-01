import { sessionFetch } from "./session.mjs";
import { MAP_VIEWS } from "./map/view-definitions.mjs";

const API_PREFIX = "/api/design-explorer/continuous-assurance/";

const ROUTES = Object.freeze({
  "system-map": {
    appPath: "/continuous-assurance/system-map/",
    apiPath: `${API_PREFIX}system-map`,
    query: ["snapshot_id"],
    kinds: ["continuous-assurance-map"],
  },
  system: {
    appPath: "/continuous-assurance/",
    apiPath: `${API_PREFIX}system`,
    query: [],
    kinds: ["continuous-assurance-snapshot-status"],
  },
  perspective: {
    appPath: "/continuous-assurance/perspective/",
    apiPath: `${API_PREFIX}perspective`,
    query: ["snapshot_id", "perspective_id"],
    kinds: ["continuous-assurance-reading"],
  },
  facet: {
    appPath: "/continuous-assurance/facet/",
    apiPath: `${API_PREFIX}facet`,
    query: ["snapshot_id", "facet_id"],
    kinds: ["continuous-assurance-reading"],
  },
  "facet-connection": {
    appPath: "/continuous-assurance/facet-connection/",
    apiPath: `${API_PREFIX}facet-connection`,
    query: [
      "snapshot_id",
      "focus_id",
      "direction",
      "category",
      "aggregate",
      "limit",
      "support_limit",
      "cursor",
    ],
    kinds: ["continuous-assurance-reading"],
  },
  "source-document": {
    appPath: "/continuous-assurance/source-document/",
    apiPath: `${API_PREFIX}source-document`,
    query: ["snapshot_id", "source_document_id"],
    kinds: ["continuous-assurance-reading"],
  },
  diagram: {
    appPath: "/continuous-assurance/diagram/",
    apiPath: `${API_PREFIX}diagram`,
    query: ["snapshot_id", "diagram_id"],
    kinds: ["continuous-assurance-reading"],
  },
  "connected-model": {
    appPath: "/continuous-assurance/connected-model/",
    apiPath: `${API_PREFIX}connected-model`,
    query: [
      "snapshot_id",
      "aggregate",
      "focus_id",
      "lens_id",
      "limit",
      "support_limit",
      "cursor",
    ],
    kinds: ["continuous-assurance-reading"],
  },
});

const ROUTE_BY_APP_PATH = new Map();
const ROUTE_BY_API_PATH = new Map();
for (const [id, route] of Object.entries(ROUTES)) {
  ROUTE_BY_APP_PATH.set(route.appPath, { id, ...route });
  ROUTE_BY_APP_PATH.set(route.appPath.replace(/\/$/, ""), { id, ...route });
  ROUTE_BY_API_PATH.set(route.apiPath, { id, ...route });
}

ROUTE_BY_APP_PATH.set("/", ROUTE_BY_APP_PATH.get("/continuous-assurance/"));

class ContinuousAssuranceApiError extends Error {
  constructor({ status = 0, code = "transport-failure", message, systemApiHref }) {
    super(message || "Design Explorer could not load the design graph.");
    this.name = "ContinuousAssuranceApiError";
    this.status = status;
    this.code = code;
    this.systemApiHref = systemApiHref || `${API_PREFIX}system`;
  }
}

function mapHref(snapshotId, focusId = null, view = null) {
  const params = new URLSearchParams({ snapshot_id: snapshotId });
  if (focusId) params.set("focus_id", focusId);
  const query = MAP_VIEWS[view]?.query;
  if (query === "design") params.set("design", view);
  return `/continuous-assurance/system-map/?${params}${query === "flag" ? "&" + view : ""}`;
}

function mapViewForQuery(params) {
  const flag = Object.keys(MAP_VIEWS).find(id => MAP_VIEWS[id].query === "flag" && params.has(id));
  if (flag) return flag;
  const design = params.get("design");
  return MAP_VIEWS[design]?.query === "design" ? design : null;
}

function routeForLocation(location) {
  return ROUTE_BY_APP_PATH.get(location.pathname) || null;
}

function navigationTargetId(href) {
  return ["facet_id", "perspective_id", "source_document_id", "diagram_id", "focus_id"]
    .map(key => href.searchParams.get(key)).find(Boolean);
}

function copyAllowedQuery(source, allowed) {
  const query = new URLSearchParams();
  for (const name of allowed) {
    for (const value of source.getAll(name)) query.append(name, value);
  }
  return query;
}

function apiHrefForLocation(location) {
  const route = routeForLocation(location);
  if (!route) return null;
  const query = copyAllowedQuery(
    new URLSearchParams(location.search),
    route.query,
  );
  const suffix = query.size ? `?${query}` : "";
  return `${route.apiPath}${suffix}`;
}

function apiHrefForRoute(location, route) {
  return route ? apiHrefForLocation(location) : null;
}

function assertLocalApiHref(apiHref, origin) {
  const parsed = new URL(apiHref, origin);
  if (parsed.origin !== origin || !ROUTE_BY_API_PATH.has(parsed.pathname)) {
    throw new ContinuousAssuranceApiError({
      code: "invalid-response",
      message: "The server returned an unsupported model link.",
    });
  }
  return parsed;
}

function apiHrefWithCursor(apiHref, cursor, origin) {
  const parsed = assertLocalApiHref(apiHref, origin);
  parsed.searchParams.set("cursor", cursor);
  return `${parsed.pathname}?${parsed.searchParams}`;
}

function apiHrefWithoutCursor(apiHref, origin) {
  const parsed = assertLocalApiHref(apiHref, origin);
  parsed.searchParams.delete("cursor");
  const suffix = parsed.searchParams.size ? `?${parsed.searchParams}` : "";
  return `${parsed.pathname}${suffix}`;
}

function payloadMatchesRoute(route, payload) {
  return (
    payload
    && route.kinds.includes(payload.kind)
    && (payload.kind !== "continuous-assurance-reading" || payload.view === route.id)
  );
}

async function fetchContinuousAssurance(apiHref, options = {}) {
  const origin = options.origin || window.location.origin;
  const fetchImpl = options.fetchImpl || sessionFetch;
  const parsed = assertLocalApiHref(apiHref, origin);
  let response;
  try {
    response = await fetchImpl(`${parsed.pathname}${parsed.search}`, {
      headers: { Accept: "application/json" },
      cache: "no-store",
    });
  } catch {
    throw new ContinuousAssuranceApiError({
      message: "Design Explorer could not reach the local server. Run ca browse again if the server stopped.",
    });
  }

  let payload;
  try {
    payload = await response.json();
  } catch {
    throw new ContinuousAssuranceApiError({
      status: response.status,
      code: "invalid-response",
      message: "The local server returned an unreadable response.",
    });
  }

  if (!response.ok) {
    throw new ContinuousAssuranceApiError({
      status: response.status,
      code: payload?.error?.code || "transport-failure",
      message: payload?.error?.message || response.statusText,
      systemApiHref: payload?.error?.system_api_href,
    });
  }
  return payload;
}

export {
  mapHref,
  mapViewForQuery,
  navigationTargetId,
  API_PREFIX,
  ContinuousAssuranceApiError,
  apiHrefForLocation,
  apiHrefForRoute,
  apiHrefWithCursor,
  apiHrefWithoutCursor,
  assertLocalApiHref,
  fetchContinuousAssurance,
  payloadMatchesRoute,
  routeForLocation,
};
