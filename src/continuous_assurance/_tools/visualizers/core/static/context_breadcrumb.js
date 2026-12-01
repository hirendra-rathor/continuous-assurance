function breadcrumbSeparator() {
  const separator = document.createElement("span");
  separator.className = "breadcrumb-separator";
  separator.textContent = "/";
  separator.setAttribute("aria-hidden", "true");
  return separator;
}

function breadcrumbLink({ href, label }) {
  const link = document.createElement("a");
  link.href = href;
  link.textContent = label;
  return link;
}

export function applyContextBreadcrumb({
  breadcrumbId,
  contextIdParam,
  contextLabelParam,
  ancestors = [],
  contextHref,
}) {
  const breadcrumb = document.getElementById(breadcrumbId);
  if (!breadcrumb) return false;

  const params = new URLSearchParams(window.location.search);
  const contextId = params.get(contextIdParam);
  if (!contextId) {
    breadcrumb.replaceChildren();
    breadcrumb.hidden = true;
    return false;
  }

  const entries = [
    ...ancestors,
    {
      href: contextHref(contextId),
      label: params.get(contextLabelParam) || contextId,
    },
  ];
  const nodes = [];
  entries.forEach((entry, index) => {
    if (index > 0) nodes.push(breadcrumbSeparator());
    nodes.push(breadcrumbLink(entry));
  });
  breadcrumb.replaceChildren(...nodes);
  breadcrumb.hidden = false;
  return true;
}

export function applyProblemBreadcrumb(
  breadcrumbId = "problemBreadcrumb",
) {
  return applyContextBreadcrumb({
    breadcrumbId,
    contextIdParam: "problem",
    contextLabelParam: "problem_label",
    ancestors: [
      {
        href: "/semantic-areas/",
        label: "Semantic Areas",
      },
      { href: "/problems/", label: "Problem statements" },
    ],
    contextHref: (problemId) =>
      `/problems/${encodeURIComponent(problemId)}/`,
  });
}
