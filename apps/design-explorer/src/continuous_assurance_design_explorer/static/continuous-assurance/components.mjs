import { element, link } from "./dom.mjs";
import {
  diagnosticCounts,
  plural,
  sourceLocationText,
} from "./format.mjs";
import { clearOrigin, readOrigin } from "./state.mjs";

function breadcrumbs(items) {
  const navigation = element("nav", {
    className: "ca-breadcrumbs",
    attrs: { "aria-label": "Breadcrumb" },
  });
  const list = element("ol");
  for (const [index, item] of items.entries()) {
    const current = item.current || index === items.length - 1;
    const content = item.href && !current
      ? link(item.label, item.href)
      : element("span", {
        text: item.label,
        attrs: current ? { "aria-current": "page" } : {},
      });
    list.append(element("li", {}, content));
  }
  navigation.append(list);
  return navigation;
}

function diagnosticCountLabel(counts) {
  const parts = [];
  if (counts.errors) parts.push(plural(counts.errors, "error"));
  if (counts.warnings) parts.push(plural(counts.warnings, "warning"));
  return parts.join(" · ") || "No diagnostics";
}

function sourceLocation(location, className = "") {
  return element("code", {
    className: `ca-source-location ${className}`.trim(),
    text: sourceLocationText(location),
  });
}

function diagnosticsDisclosure(diagnostics = [], suppliedCounts = null, options = {}) {
  const counts = suppliedCounts || diagnosticCounts(diagnostics);
  const details = element("details", {
    className: `ca-diagnostics ${options.className || ""}`.trim(),
  });
  const label = options.label || "Source & diagnostics";
  details.append(element("summary", {},
    element("span", { text: label }),
    element("span", {
      className: "ca-diagnostic-count",
      text: diagnosticCountLabel(counts),
    }),
  ));
  if (!diagnostics.length) {
    details.append(element("p", {
      className: "ca-empty-copy",
      text: "No source diagnostics are reported for this scope.",
    }));
    return details;
  }

  const list = element("ul", { className: "ca-diagnostic-list" });
  for (const diagnostic of diagnostics) {
    const item = element("li", {
      className: `ca-diagnostic ca-diagnostic-${diagnostic.severity}`,
    });
    item.append(
      element("div", { className: "ca-diagnostic-heading" },
        element("code", { text: diagnostic.code }),
        element("span", {
          className: "ca-diagnostic-severity",
          text: diagnostic.severity,
        }),
      ),
      element("p", { text: diagnostic.message }),
    );
    if (diagnostic.scope?.label) {
      item.append(element("p", {
        className: "ca-diagnostic-scope",
        text: `${diagnostic.scope.kind}: ${diagnostic.scope.label}`,
      }));
    }
    if (diagnostic.source_location) item.append(sourceLocation(diagnostic.source_location));
    list.append(item);
  }
  details.append(list);
  return details;
}

function readingDiagnostics(items) {
  if (!items?.length) return null;
  return diagnosticsDisclosure(items.map(item => {
    const location = item.source_location || item.location;
    return { ...item, severity: item.severity || "warning", source_location: location ? {
      document: `${location.repository} · ${location.path}`,
      line: `${location.span.start.line}:${location.span.start.column}`,
    } : null };
  }), null, { label: "Diagnostics" });
}

function actionLink(label, href, options = {}) {
  return link(label, href, {
    className: [
      "ca-action-link",
      options.secondary ? "ca-action-secondary" : "",
      options.className || "",
    ].filter(Boolean).join(" "),
    attrs: options.attrs || {},
  });
}

function originStrip(targetId) {
  const origin = readOrigin(targetId);
  if (!origin) return null;
  const returnLink = actionLink(`Return to ${origin.originLabel}`, origin.originHref, {
    secondary: true,
  });
  returnLink.addEventListener("click", () => clearOrigin());
  return element("aside", {
    className: "ca-origin-strip",
    attrs: { "aria-label": "Previous page" },
  },
  element("p", {},
    "Opened from ",
    element("strong", { text: origin.originLabel }),
    origin.predicate === "navigation" ? "" : ` via “${origin.predicate}”`,
  ),
  returnLink,
  );
}

export {
  actionLink,
  breadcrumbs,
  diagnosticCountLabel,
  diagnosticsDisclosure,
  originStrip,
  readingDiagnostics,
};
