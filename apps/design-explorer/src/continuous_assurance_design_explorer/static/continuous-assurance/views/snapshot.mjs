import { setDocumentTitle } from "/assets/design-explorer/shell.js";
import { element, replace } from "../dom.mjs";
import { areaIcon } from "/assets/design-explorer/icons.js";
import { mapHref } from "../routing.mjs";
import { groupPerspectives, hasSystemMap, modelTitle, sourceStatusLabel, updateRecommendation } from "../workspace.mjs";

function statusLabel(value) {
  const words = value.replaceAll("-", " ");
  return words.charAt(0).toUpperCase() + words.slice(1);
}

function sourceLocation(location) {
  const { line, column } = location.span.start;
  return `${location.repository}:${location.path}:${line}:${column}`;
}

function findings(diagnostics) {
  if (!diagnostics.length) return null;
  return element("details", { className: "ca-dependency-disclosure" },
    element("summary", { text: `Diagnostics (${diagnostics.length})` }),
    element("ul", {}, diagnostics.map((item) => element("li", {},
      element("strong", { text: `${item.severity}: ${item.code}` }),
      element("p", { text: item.message }),
      item.location ? element("code", {
        text: sourceLocation(item.location),
      }) : null,
    ))),
  );
}

function replacementFailure(attempt) {
  if (!attempt) return null;
  return element("section", { className: "ca-section", attrs: { role: "alert" } },
    element("h2", { text: "Replacement was not activated" }),
    element("p", { text: "The previous snapshot and its validation report remain active." }),
    element("p", {}, "Attempted build ", element("code", { text: attempt.build_id })),
    element("p", { text: `Graph loading: ${attempt.loading} · Graph compilation: ${attempt.compilation}` }),
    findings(attempt.qualification?.preparation.diagnostics || attempt.validation.diagnostics),
    element("details", {}, element("summary", { text: "Attempt's recorded validation basis" }), qualificationDetails(attempt.qualification, attempt.reported_validation)));
}

function qualificationDetails(qualification, reported) {
  if (!qualification) return element("div", { className: "ca-validation-basis" },
    element("p", { text: "Local verification: unverified. This capture provides inspection access without trusted qualification." }),
    reported ? element("p", { text: `Author-reported validation: ${reported.outcome} · ${reported.coverage} coverage · attempt ${reported.attempt}` }) : null,
    element("p", { text: "Update the design graph to complete and confirm its checks before relying on the recorded result." }));
  const health = qualification.validation;
  const preparation = qualification.preparation;
  const storage = preparation.model_storage;
  return element("div", { className: "ca-validation-basis" },
    element("p", { text: `Validated source: ${health.source_revision.repository} at ${health.source_revision.commit}` }),
    element("p", { text: `Recorded validation: ${health.outcome} · ${health.coverage} coverage · attempt ${health.attempt}` }),
    element("p", { text: `Validation software: ${health.software_release} · Graph preparation software: ${preparation.software_release}` }),
    element("p", { text: storage.kind === "local-files" ? `Model storage: local files at ${storage.root}; no storage commit qualified`
      : storage.kind === "local" ? "Model storage: local output" : `Model storage: ${storage.path} at ${storage.commit}` }),
    element("p", { text: "Locally verified authoring validation is reused. Graph preparation describes this capture. Direct model edits require the model review workflow before consumption." }));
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

function updateAdvice(payload) {
  const reason = updateRecommendation(payload);
  if (!reason) return null;
  return element("section", { className: "ca-update-note", attrs: { "aria-label": "Update recommendation" } },
    element("h2", { text: "Update recommended" }),
    element("p", { text: reason }),
    element("details", { className: "ca-update-help" }, element("summary", { text: "How to update" }),
      element("p", { text: "Ask your coding assistant to update this system’s design graph and complete its checks. Then reopen the Explorer." }),
      element("p", { text: "Incomplete checks are a reason to update the existing graph. They do not, by themselves, call for deleting it and creating it again." })));
}

function renderSnapshot(root, payload) {
  root.dataset.view = "system";
  root.setAttribute("aria-busy", "false");
  const title = modelTitle(payload.reading || []);
  setDocumentTitle("System overview");
  const report = payload.validation;
  const qualification = payload.qualification;
  // The Compact modeler records one whole-model result, without legacy
  // per-Perspective execution reports. Keep its declared members navigable.
  const perspectives = report.perspectives.length ? report.perspectives : report.scope.perspectives.map(perspective => ({
    perspective, validation: report.outcome, coverage: report.coverage, diagnostics: [],
  }));
  const available = new Set(payload.availability.filter(item => item.available).map(item => item.perspective));
  const contexts = report.inputs.contexts || [];
  const members = new Map(contexts.flatMap(item => item.perspectives).map(item => [item.id, item]));
  const reading = new Map((payload.reading || []).map(item => [item.id, item]));
  const multipleSystems = groupPerspectives(payload.reading || []).length > 1;
  const records = [];
  const cards = perspectives.map(item => {
    const entry = reading.get(item.perspective);
    const member = members.get(item.perspective);
    records.push(element("div", { className: "ca-perspective-record", dataset: { perspectiveId: item.perspective } },
      element("strong", { text: entry?.label || item.perspective }),
      member ? element("p", { className: "ca-corpus-context", text: `Version ${member.version}` }) : null,
      element("p", { className: "ca-card-validation", text: `${qualification ? "Last recorded validation" : "Inspection validation"}: ${statusLabel(item.validation)} · Validation coverage: ${statusLabel(item.coverage)}` })));
    return element("article", {
      className: `ca-perspective-card ca-snapshot-perspective${entry ? " design-explorer-clickable-card" : ""}`, dataset: { perspectiveId: item.perspective },
    },
      areaIcon(entry?.area_id, { badge: true }),
      element("div", { className: "ca-perspective-copy" },
        multipleSystems && entry ? element("p", { className: "ca-kicker", text: entry.system.label }) : null,
        element("h3", {}, entry ? element("a", { className: "design-explorer-card-action", href: entry.href, text: entry.label }) : item.perspective),
        perspectiveDescriptions[entry?.area_id] ? element("p", { className: "ca-perspective-description", text: perspectiveDescriptions[entry.area_id] }) : null,
        available.has(item.perspective) ? null : element("strong", { className: "ca-availability-unavailable", text: "Unavailable in this preparation" }),
        findings(item.diagnostics),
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
    updateAdvice(payload),
    payload.reload?.error ? element("p", { attrs: { role: "alert" }, text: payload.reload.error }) : null,
    replacementFailure(payload.replacement_attempt),
    element("section", { className: "ca-section" },
      element("h2", { text: title === "System overview" ? "Read about the system" : `Read about ${title}` }),
      element("div", { className: "ca-perspective-grid" }, cards)),
    findings(qualification?.preparation.diagnostics || []), findings(report.diagnostics), findings(payload.reading_diagnostics || []),
    element("details", { className: "ca-snapshot-source" },
      element("summary", { text: "Graph details" }),
      element("p", { className: "ca-source-status", text: sourceStatusLabel(payload.source_status) }),
      payload.source_status ? element("p", { text: `Working tree: ${payload.source_status.working_tree}. This includes local graph files when tracked or untracked in the source checkout.` }) : null,
      element("dl", { className: "ca-snapshot-status" },
        ...Object.entries({ "Graph loading": payload.loading, "Graph build": payload.compilation,
          [qualification ? "Last recorded validation" : "Inspection validation"]: report.outcome, "Validation coverage": report.coverage }).map(([name, value]) =>
          element("div", {}, element("dt", { text: name }), element("dd", { text: statusLabel(value) }))),
      ),
      element("p", { className: "ca-local-verification", text: `Local verification: ${qualification ? "locally verified" : "unverified"}` }),
      ...contexts.map(item => element("p", { className: "ca-corpus-context", text: item.corpus })),
      element("p", { text: `Source: ${payload.workspace.source_root}` }),
      payload.source_status ? element("p", { text: `Observed at capture start: ${payload.source_status.observed_at} · Branch: ${payload.source_status.branch || "unknown"}` }) : null,
      payload.source_status?.basis_revision ? element("p", { text: `Recorded source basis: ${payload.source_status.basis_revision}` }) : null,
      element("p", { text: "Commit distance compares the recorded source commit with local Git history. To assess the model’s accuracy, compare its claims with the source, including any uncommitted changes." }),
      element("p", { text: `Graph files: ${payload.workspace.model_root}` }),
      element("p", { text: `Modeler: ${payload.workspace.modeler.id} revision ${payload.workspace.modeler.revision}` }),
      qualificationDetails(qualification, payload.reported_validation), ...records),
  );
}

export { renderSnapshot, renderSnapshotProgress };
