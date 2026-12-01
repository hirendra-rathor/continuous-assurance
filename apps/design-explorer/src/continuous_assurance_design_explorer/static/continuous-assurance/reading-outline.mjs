// Build two navigation levels from captured headings without browser state.
export function outlineSections(outline, titleAnchor = null) {
  const sections = [];
  const ancestors = [];
  for (const heading of outline) {
    if (heading.anchor === titleAnchor) continue;
    while (ancestors.length && ancestors.at(-1).level >= heading.level) ancestors.pop();
    const section = { ...heading, children: [] };
    const parent = ancestors.at(-1);
    (parent ? parent.children : sections).push(section);
    ancestors.push(section);
  }
  // Preserve authored parentage before limiting the rendered navigation depth.
  return sections.map(section => ({
    ...section,
    children: section.children.map(({ children, ...heading }) => heading),
  }));
}
