function plural(count, singular, pluralForm = `${singular}s`) {
  return `${count} ${count === 1 ? singular : pluralForm}`;
}

function diagnosticCounts(diagnostics = []) {
  return diagnostics.reduce(
    (counts, diagnostic) => {
      if (diagnostic.severity === "warning") counts.warnings += 1;
      if (diagnostic.severity === "error") counts.errors += 1;
      return counts;
    },
    { errors: 0, warnings: 0 },
  );
}

function sourceLocationText(location) {
  if (!location) return "Source location unavailable";
  const parts = [location.document];
  if (location.fragment) parts.push(`#${location.fragment}`);
  if (location.element?.kind) {
    const index = location.element.index
      ? ` ${location.element.index}`
      : "";
    parts.push(`${location.element.kind}${index}`);
  }
  if (location.line) parts.push(`line ${location.line}`);
  return parts.join(" · ");
}

export {
  diagnosticCounts,
  plural,
  sourceLocationText,
};
