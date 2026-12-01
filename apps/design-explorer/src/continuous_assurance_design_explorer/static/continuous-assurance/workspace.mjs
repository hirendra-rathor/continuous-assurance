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
  if (!status) return "Source commit distance is unknown.";
  if (status.state === "ahead") return `Source checkout is ${status.ahead} commit${status.ahead === 1 ? "" : "s"} ahead of the model’s recorded source basis.`;
  if (status.state === "behind") return `Source checkout is ${status.behind} commit${status.behind === 1 ? "" : "s"} behind the model’s recorded source basis.`;
  if (status.state === "equal") return "Source checkout is at the model’s recorded source commit.";
  if (status.state === "diverged") return `Source checkout has diverged from the recorded basis: ${status.ahead} commits ahead and ${status.behind} behind.`;
  return `Source commit distance is unknown. ${status.reason || "No usable recorded basis is available."}`;
}

// A readable graph does not establish completed or currently applicable checks.
export function updateRecommendation(payload) {
  if (payload.loading !== "complete" || payload.compilation !== "complete") {
    return "The design graph could not be fully opened. See Diagnostics for the reason. Ask your coding assistant to update the graph and resolve the reported problems, then reopen the Explorer.";
  }
  if (payload.validation.outcome === "fail") {
    return "The design graph opened, but its checks reported problems. See Diagnostics for the details. Ask your coding assistant to update the graph and resolve them before relying on it for a change.";
  }
  if (!payload.qualification && payload.reported_validation?.outcome === "pass") {
    return "The design graph opened, but its author-reported passing checks could not be confirmed here. See Diagnostics for the reason. Update the graph to confirm its checks before relying on it for a change.";
  }
  if (payload.validation.outcome !== "pass" || payload.validation.coverage !== "complete") {
    return "The design graph opened successfully, but its checks are incomplete. You can explore it now. Update it to complete the checks before relying on it for a change.";
  }
  if (!payload.qualification) {
    return "The design graph opened successfully, but its recorded checks have not been confirmed here. Update it before relying on it for a change.";
  }
  if (payload.qualification.preparation.diagnostics.some(item => item.code === "design-explorer.qualification-stale")) {
    return "The design graph opened using earlier checks. Changes to the source, graph storage, or supporting definitions mean those checks no longer confirm the current setup. See Diagnostics for the reason, and update the graph before relying on it for a change.";
  }
  return null;
}
