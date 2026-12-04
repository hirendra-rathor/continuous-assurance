// Present shared query results; question eligibility and graph semantics belong
// to the corpus lens service. Pagination retains each bounded support chunk.
import { evidenceDetails } from "./evidence.mjs";
import { button, element } from "../dom.mjs";

const OMISSIONS = Object.freeze({
  empty: "No recorded support was found in this snapshot.",
  unsupported: "The required relationship meanings are not registered in this snapshot.",
  inapplicable: "The registered relationship meanings do not apply to this selection.",
  incomplete: "Availability or query limits prevented a complete answer.",
});

function locationText(location) {
  return `${location.path}:${location.span.start.line}:${location.span.start.column}`;
}

function selectionHref(href, selection) {
  const url = new URL(href, window.location.origin);
  url.searchParams.delete("cursor");
  for (const [key, value] of Object.entries(selection)) url.searchParams.set(key, String(value));
  return url.pathname + url.search;
}

function referenceLinks(payload) {
  if (!payload.connections_href) return null;
  return element("nav", { className: "ca-connection-controls", attrs: { "aria-label": "Connection categories" } },
    [["All connections", "all", "both"], ["Recorded relationships", "claims", "both"],
     ["Incoming claims", "claims", "incoming"], ["Outgoing claims", "claims", "outgoing"],
     ["References", "references", "outgoing"], ["Referenced by", "references", "incoming"]].map(([text, category, direction]) =>
      element("a", { className: "ca-action-link ca-action-secondary", text,
        href: selectionHref(payload.connections_href, { category, direction, aggregate: payload.connection_options?.aggregate || false }),
        attrs: { "aria-current": payload.view === "facet-connection" && (payload.connection_options?.category || "all") === category
          && (payload.connection_options?.direction || "both") === direction ? "page" : null },
      })),
  );
}

function connectionCards(records, endpoints, evidence, labels) {
  const endpoint = id => {
    const item = endpoints.get(id);
    return element(item?.href ? "a" : "code", { href: item?.href, text: item?.label || id, attrs: { title: id } });
  };
  const direction = (value, predicate) => element("div", { className: "ca-reading-connection" },
    endpoint(value.source), element("span", { text: ` → ${labels?.[predicate] || predicate} → `, attrs: { title: predicate } }), endpoint(value.target));
  const card = record => {
    if (record.category === "derived") {
      return element("article", { className: "ca-relationship-card ca-derived-connection", dataset: { category: "derived" } },
        element("p", { className: "ca-kicker", text: "Summary of topic connections" }),
        direction(record, record.predicate || "references"),
        element("p", { text: `Supporting connections ${record.support_offset + 1}–${record.support_offset + record.supports.length} of ${record.total_supports} found by this query. This summary adds no separate relationship between the topics. Expand it to see the original connections.` }),
        element("details", { className: "ca-connection-supports" },
          element("summary", { text: "Inspect supporting relationships" }), record.supports.map(card)),
      );
    }
    const value = record.claim || record.reference || record.edge;
    const kind = { "relationship-claim": "Recorded relationship", "content-reference": "Content reference", structural: "Structural relationship" }[record.category];
    return element("article", { className: "ca-relationship-card", dataset: { category: record.category } },
      element("p", { className: "ca-kicker", text: kind }), direction(value, value.predicate || "references"),
      (value.context || record.context) ? element("p", { text: value.context || record.context }) : null,
      value.conditions?.length ? element("p", { text: `Conditions: ${value.conditions.join("; ")}` }) : null,
      value.evidence ? element("details", { className: "ca-source-disclosure" },
        element("summary", { text: `Evidence: ${value.evidence.length ? `${value.evidence.length} reference${value.evidence.length === 1 ? "" : "s"}` : "None declared"}` }),
        value.evidence.map(id => {
          const item = evidence.get(id);
          return element("div", {}, element("strong", { text: item?.content.title || "Evidence unavailable" }),
            item ? element("pre", {}, element("code", { text: evidenceDetails(item.content) })) : element("code", { text: id }));
        })) : null,
      value.accepts ? element("p", { text: `Accepted Semantic Area releases: ${value.accepts}` }) : null,
      (value.location || value.origin) ? element("code", { className: "ca-connection-source", text: locationText(value.location || value.origin) }) : null,
    );
  };
  return records.map(card);
}

function connectionPage(payload, services, diagnostics) {
  const isLens = payload.view === "connected-model";
  let result = payload.lens_result || payload.connection_result;
  const endpoints = new Map(payload.endpoints.map(item => [item.id, item]));
  const evidence = new Map(payload.evidence.map(item => [item.id, item]));
  const records = element("div", { className: "ca-relationship-list" }, connectionCards(result.records, endpoints, evidence, payload.predicate_labels));
  const notice = element("p", { className: "ca-connection-progress", attrs: { role: "status", "aria-live": "polite" } });
  const findings = element("div");
  const more = button("Load more connections", { className: "ca-action-link" });
  const allDiagnostics = new Map();
  let incomplete = false;
  const rememberCoverage = page => {
    for (const item of [...page.diagnostics, ...result.diagnostics]) allDiagnostics.set(JSON.stringify(item), item);
    // A continuation alone does not indicate lost coverage. Retain every other
    // qualification for as long as records from that page remain displayed.
    incomplete ||= result.truncated || result.unavailable_perspectives.length > 0 || allDiagnostics.size > 0
      || ((page.complete === false || result.complete === false) && !result.next_cursor);
  };
  const update = () => {
    more.hidden = !result.next_cursor;
    notice.textContent = incomplete ? "This answer is incomplete; diagnostics, query limits, or unavailable Perspectives may hide further support."
        + (result.next_cursor ? " More connections or supporting relationships remain on the next page." : "")
      : result.next_cursor ? "More connections or supporting relationships remain on the next page."
      : result.state && result.state !== "matched" ? OMISSIONS[result.state]
      : records.children.length ? "All connections returned for this selection are shown." : "No connections were found in this snapshot.";
    findings.replaceChildren();
    const diagnostic = diagnostics([...allDiagnostics.values()]);
    if (diagnostic) findings.append(diagnostic);
  };
  more.addEventListener("click", async () => {
    more.disabled = true;
    try {
      const next = await services.fetchPage(services.apiHrefWithCursor(services.currentApiHref, result.next_cursor));
      if (next.snapshot_id !== payload.snapshot_id || next.id !== payload.id || next.view !== payload.view
          || next.lens_result?.lens.id !== payload.lens_result?.lens.id) throw new Error("The next page does not match this selection.");
      for (const item of next.endpoints) endpoints.set(item.id, item);
      for (const item of next.evidence) evidence.set(item.id, item);
      result = next.lens_result || next.connection_result;
      records.append(...connectionCards(result.records, endpoints, evidence, payload.predicate_labels));
      rememberCoverage(next);
      update();
    } catch (error) {
      if (!services.handleApiError(error)) notice.textContent = error.message || "The next page could not be loaded. Retry to continue.";
    } finally { more.disabled = false; }
  });
  rememberCoverage(payload);
  update();
  return element("section", { className: "ca-connected-reading" },
    element("p", {}, "Selected focus: ", element("a", { href: payload.focus.href, text: payload.focus.label })),
    element("p", { className: "ca-hero-copy", text: "See the direct connections for this selection, including its topics and sections. Each arrow follows the recorded relationship." }),
    referenceLinks(payload),
    element("nav", { className: "ca-connection-controls", attrs: { "aria-label": "Connection detail" } },
      [["Individual connections", false], ["Facet summaries", true]].map(([text, aggregate]) => element("a", {
        className: "ca-action-link ca-action-secondary", text,
        href: selectionHref(services.currentHref(), { aggregate }),
        attrs: { "aria-current": payload.connection_options.aggregate === aggregate ? "page" : null },
      }))),
    isLens && result.missing_predicates.length ? element("p", { className: "ca-lens-omissions", text: `This question currently uses the registered subset of its relationship meanings. Missing: ${result.missing_predicates.join(", ")}.` }) : null,
    records, notice, findings, more,
    element("details", { className: "ca-source-disclosure" }, element("summary", { text: "Captured corpus sources" }),
      payload.context.provenance.repositories.map(repo => element("p", {}, element("strong", { text: repo.id }), " · ",
        element("code", { text: repo.revision || "Local tooling resources captured for this snapshot" })))),
  );
}

export { connectionCards, connectionPage, locationText, referenceLinks };
