// Present one workspace while preserving the modeled system identities.

export function groupPerspectives(perspectives) {
  const systems = new Map();
  for (const item of perspectives) {
    if (!systems.has(item.system.id)) systems.set(item.system.id, { ...item.system, perspectives: [] });
    systems.get(item.system.id).perspectives.push(item);
  }
  return [...systems.values()];
}

export function singleSystemLabel(perspectives) {
  const systems = groupPerspectives(perspectives);
  return systems.length === 1 ? systems[0].label : null;
}

export function modelTitle(perspectives) {
  return singleSystemLabel(perspectives) ?? "System overview";
}

export function overviewHref() { return "/"; }

export function workspaceLabel(workspace) {
  if (!workspace) return "Selected model";
  const { id, revision } = workspace.modeler;
  return `${id.charAt(0).toUpperCase()}${id.slice(1)} modeler · Revision ${revision}`;
}

export function hasSystemMap(payload) {
  return Boolean(payload.snapshot_id && (payload.reading || payload.view));
}

export function sourceStatusLabel(status) {
  if (!status) return "Git status unavailable.";
  const location = status.branch === "detached HEAD" ? "On a detached Git commit"
    : status.branch ? `On ${status.branch}` : "Local checkout";
  const count = n => `${n} commit${n === 1 ? "" : "s"}`;
  let relation = "commit comparison unavailable";
  if (status.state === "equal") relation = "at the same commit";
  if (status.state === "ahead") relation = `${count(status.ahead)} ahead of the graph`;
  if (status.state === "behind") relation = `${count(status.behind)} behind the graph`;
  if (status.state === "diverged") relation = `${count(status.ahead)} ahead and ${count(status.behind)} behind the graph`;
  const changes = { clean: "with no uncommitted changes", modified: "with uncommitted changes" }[status.working_tree] || "local changes unknown";
  const summary = `${location}${status.state === "equal" ? " " : ", "}${relation}, ${changes}.`;
  const reason = status.state === "unknown" && status.reason?.trim();
  return reason ? `${summary} ${reason}` : summary;
}

// Readers can open a graph even when its recorded checks no longer apply.
export function updateRecommendation(payload) {
  if (payload.loading !== "complete" || payload.compilation !== "complete") return "The design graph could not be fully opened.";
  if (payload.validation.outcome === "fail") return "The design graph’s checks reported problems.";
  if (!payload.qualification && payload.reported_validation?.outcome === "pass") return "The graph records a passing result, but Explorer could not verify it.";
  if (payload.validation.outcome !== "pass" || payload.validation.coverage !== "complete") return "The design graph’s checks are incomplete.";
  if (!payload.qualification) return "Explorer could not verify the graph’s recorded checks.";
  if (payload.qualification.preparation.diagnostics.some(item => item.code === "design-explorer.qualification-stale"))
    return "Explorer could not confirm that the recorded checks still apply to this checkout.";
  return null;
}
