import { setDocumentTitle } from "/assets/design-explorer/shell.js";
import { element, isUnmodifiedClick, replace } from "../dom.mjs";
import { areaIcon } from "/assets/design-explorer/icons.js";
import { mapHref } from "../routing.mjs";
import { groupPerspectives, hasSystemMap, modelTitle, sourceStatusLabel, updateRecommendation } from "../workspace.mjs";

function statusLabel(value) {
  const words = value.replaceAll("-", " ");
  return words.charAt(0).toUpperCase() + words.slice(1);
}

function sourceLocation(location) {
  const { line, column } = location.span.start;
  return `${location.path}:${line}:${column}`;
}

function overviewDiagnostics({ qualification, validation, reading_diagnostics = [] }) {
  const items = [...(qualification?.preparation.diagnostics || []), ...validation.diagnostics,
    ...validation.perspectives.flatMap(scope => scope.diagnostics || []), ...reading_diagnostics];
  // A graph and its perspectives may report the same message at the same source location.
  const unique = new Map();
  for (const item of items) {
    const key = [item.severity, item.code, item.message, item.location && sourceLocation(item.location)];
    unique.set(JSON.stringify(key), item);
  }
  return [...unique.values()];
}

function findings(diagnostics, reason, id) {
  if (!diagnostics.length && !reason) return null;
  return element("details", { className: "ca-dependency-disclosure", id },
    element("summary", { text: diagnostics.length ? `Diagnostics (${diagnostics.length})` : "Diagnostics" }),
    reason ? element("p", { text: reason }) : null,
    diagnostics.length ? element("ul", {}, diagnostics.map((item) => element("li", {},
      element("strong", { text: `${item.severity}: ${item.code}` }),
      element("p", { text: item.message }),
      item.location ? element("code", {
        text: sourceLocation(item.location),
      }) : null,
    ))) : null,
  );
}

function replacementFailure(attempt) {
  if (!attempt) return null;
  return element("section", { className: "ca-section", attrs: { role: "alert" } },
    element("h2", { text: "Replacement was not activated" }),
    element("p", { text: "The previous snapshot and its validation report remain active." }),
    element("p", {}, "Attempted build ", element("code", { text: attempt.build_id })),
    element("p", { text: `Graph loading: ${attempt.loading} · Graph compilation: ${attempt.compilation}` }),
    findings(attempt.qualification?.preparation.diagnostics || attempt.validation.diagnostics));
}

function renderSnapshotProgress(root) {
  root.replaceChildren(element("p", {
    className: "ca-loading", attrs: { role: "status", "aria-live": "polite" },
    text: "Opening the design graph…",
  }));
}

const perspectiveDescriptions = {
  "area:domain": "Read about the system’s purpose, concepts, participants, capabilities, and rules.",
  "area:architecture": "See how responsibilities are divided across the system.",
  "area:subsystem-design": "Read about the components and behavior within each subsystem.",
  "area:subsystem-interfaces": "Understand how parts of the system interact.",
  "area:state-management": "Follow the state the system maintains and how it changes.",
  "area:verification": "Explore the tests and the behavior they are intended to check.",
};

function updateAdvice(diagnostics) {
  const link = element("a", { href: "#graph-diagnostics", text: "Diagnostics" });
  link.addEventListener("click", event => {
    if (!isUnmodifiedClick(event)) return;
    event.preventDefault();
    diagnostics.open = true;
    diagnostics.querySelector("summary").focus();
  });
  return element("section", { className: "ca-update-note", attrs: { "aria-label": "Update recommendation" } },
    element("h2", { text: "Update recommended" }),
    element("p", {}, "See ", link, " for the reason."),
    element("details", { className: "ca-update-help" }, element("summary", { text: "How to update" }),
      element("p", { text: "Paste this into your coding assistant." }),
      element("p", { text: `"Update the repository's design graph."` })));
}

function renderSnapshot(root, payload) {
  root.dataset.view = "system";
  root.setAttribute("aria-busy", "false");
  const title = modelTitle(payload.reading || []);
  setDocumentTitle("System overview");
  const report = payload.validation;
  const qualification = payload.qualification;
  // A whole-model report still declares the perspectives readers can open.
  const perspectives = report.perspectives.length ? report.perspectives.map(item => item.perspective) : report.scope.perspectives;
  const available = new Set(payload.availability.filter(item => item.available).map(item => item.perspective));
  const contexts = report.inputs.contexts || [];
  const commit = payload.source_status?.basis_revision;
  const members = new Map(contexts.flatMap(item => item.perspectives).map(item => [item.id, item]));
  const reading = new Map((payload.reading || []).map(item => [item.id, item]));
  const multipleSystems = groupPerspectives(payload.reading || []).length > 1;
  const reason = updateRecommendation(payload);
  const diagnostics = findings(overviewDiagnostics(payload), reason, "graph-diagnostics");
  const releases = [];
  const cards = perspectives.map(id => {
    const entry = reading.get(id);
    const member = members.get(id);
    if (member) releases.push(element("li", { text: `${entry?.label || id} · ${member.version}` }));
    return element("article", {
      className: `ca-perspective-card ca-snapshot-perspective${entry ? " design-explorer-clickable-card" : ""}`, dataset: { perspectiveId: id },
    },
      areaIcon(entry?.area_id, { badge: true }),
      element("div", { className: "ca-perspective-copy" },
        multipleSystems && entry ? element("p", { className: "ca-kicker", text: entry.system.label }) : null,
        element("h3", {}, entry ? element("a", { className: "design-explorer-card-action", href: entry.href, text: entry.label }) : id),
        perspectiveDescriptions[entry?.area_id] ? element("p", { className: "ca-perspective-description", text: perspectiveDescriptions[entry.area_id] }) : null,
        available.has(id) ? null : element("strong", { className: "ca-availability-unavailable", text: "Unavailable in this preparation" }),
      ));
  });
  replace(root,
    element("header", { className: "ca-page-header split-hero" },
      element("div", {},
        element("div", { className: "ca-kicker", text: "Overview" }),
        element("h1", { text: title }),
        element("p", { className: "ca-hero-copy", text: `Explore how ${title === "System overview" ? "the system" : title} works through its design graph. Read the topics below, or open the graph to follow their connections.` })),
      hasSystemMap(payload) ? element("a", { className: "ca-action-link", href: mapHref(payload.snapshot_id), text: "Open design graph" }) : null,
    ),
    reason ? updateAdvice(diagnostics) : null,
    payload.reload?.error ? element("p", { attrs: { role: "alert" }, text: payload.reload.error }) : null,
    replacementFailure(payload.replacement_attempt),
    element("section", { className: "ca-section" },
      element("h2", { text: title === "System overview" ? "Read about the system" : `Read about ${title}` }),
      element("div", { className: "ca-perspective-grid" }, cards)),
    diagnostics,
    element("details", { className: "ca-snapshot-source" },
      element("summary", { text: "Graph details" }),
      element("dl", { className: "ca-git-details" },
        element("dt", { text: "Git commit used for this graph" }),
        element("dd", {}, commit ? element("code", { text: commit.slice(0, 8), attrs: { title: commit } }) : "Not recorded"),
        element("dt", { text: "Local checkout" }),
        element("dd", { className: "ca-source-status", text: sourceStatusLabel(payload.source_status) })),
      element("details", { className: "ca-technical-details" }, element("summary", { text: "Technical details" }),
        element("dl", { className: "ca-snapshot-status" },
          ...Object.entries({ "Graph loading": payload.loading, "Graph build": payload.compilation,
            [qualification ? "Last recorded validation" : "Inspection validation"]: report.outcome, "Validation coverage": report.coverage }).map(([name, value]) =>
            element("div", {}, element("dt", { text: name }), element("dd", { text: statusLabel(value) })))),
        commit ? element("p", {}, "Full Git commit ", element("code", { text: commit })) : null,
        element("p", { text: `Source directory: ${payload.workspace.source_root}` }),
        element("p", { text: `Graph files: ${payload.workspace.model_root}` }),
        element("p", { text: `Modeler: ${payload.workspace.modeler.id} revision ${payload.workspace.modeler.revision}` }),
        releases.length ? element("details", {}, element("summary", { text: "Vocabulary versions" }),
          element("ul", {}, releases)) : null)),
  );
}

export { renderSnapshot, renderSnapshotProgress };
