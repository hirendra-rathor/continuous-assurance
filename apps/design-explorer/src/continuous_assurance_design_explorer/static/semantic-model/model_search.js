import { isDefinitionNode } from "./normalization.js";
import { compareText, effectiveNodeAreaId } from "./normalization.js";

// Graph content is immutable after normalization; interaction changes only scores.
const SEARCH_INDEX = new WeakMap();

function indexGraph(graph) {
  const areaMap = new Map(graph.areas.map((area) => [area.id, area]));
  const candidates = [
    ...graph.areas.map((area) => ({
      type: "area",
      id: area.id,
      title: area.label,
      subtitle: area.path,
      area_id: area.id,
      text: [area.id, area.label, area.path, area.version, area.description,
        JSON.stringify(area.definition?.competency_questions || [])],
    })),
    ...graph.nodes.map((node) => {
      const effectiveAreaId = effectiveNodeAreaId(node);
      const effectiveArea = areaMap.get(effectiveAreaId);
      const kindLabel =
        node.kind === "unresolved"
          ? "unresolved endpoint"
          : node.kind === "context"
            ? "context endpoint"
            : node.kind.replaceAll("-", " ");
      const areaLabel =
        isDefinitionNode(node)
          ? effectiveArea?.label
          : effectiveArea
            ? `Referenced by ${effectiveArea.label}`
            : "External reference";
      return {
        type: "node",
        node_kind: node.kind,
        kind_label: kindLabel,
        id: node.id,
        title: node.label || node.name || node.id,
        subtitle: [node.handle, areaLabel, node.definition]
          .filter(Boolean)
          .join(" · "),
        area_id: effectiveAreaId,
        text: [
          node.id,
          node.label,
          node.name,
          node.handle,
          node.kind,
          kindLabel,
          node.area_id,
          node.referenced_by_area_id,
          effectiveArea?.label,
          node.definition,
          JSON.stringify(node.details || {}),
          node.constraints,
          node.treatment,
          node.raw_row,
          node.source?.path,
          ...node.occurrences.flatMap((occurrence) => [
            occurrence.relationship_id,
            occurrence.area_id,
            areaMap.get(occurrence.area_id)?.label,
            occurrence.source?.path,
            occurrence.raw_row,
          ]),
        ],
      };
    }),
    ...graph.edges.map((edge) => ({
      type: "edge",
      id: edge.id,
      title:
        edge.predicate_label ||
        edge.predicate ||
        edge.relationship_id ||
        edge.id,
      subtitle: [
        edge.relationship_id,
        areaMap.get(edge.area_id)?.label,
        edge.statement,
      ]
        .filter(Boolean)
        .join(" · "),
      area_id: edge.area_id,
      text: [
        edge.id,
        edge.relationship_id,
        edge.predicate,
        edge.predicate_label,
        edge.statement,
        edge.cardinality,
        edge.meaning,
        edge.raw_row,
        edge.source?.path,
      ],
    })),
  ];

  return candidates.map(({ text, ...candidate }) => ({
    candidate,
    haystack: normalizeSearch(text.filter(Boolean).join(" ")),
    identifier: normalizeSearch(candidate.id),
    title: normalizeSearch(candidate.title),
  }));
}

export function searchGraph(graph, query, activeAreas) {
  const normalizedQuery = normalizeSearch(query);
  const terms = normalizedQuery.split(" ").filter(Boolean);
  if (!terms.length) return [];
  if (!SEARCH_INDEX.has(graph)) SEARCH_INDEX.set(graph, indexGraph(graph));
  return SEARCH_INDEX.get(graph)
    .map(({ candidate, haystack, identifier, title }) => {
      if (!terms.every((term) => haystack.includes(term))) return null;
      const exact = identifier === normalizedQuery
        || (terms.length === 1 && (title === terms[0]
          || title === terms[0].replaceAll("-", " "))) ? 1000 : 0;
      const prefix = terms.some((term) => title.startsWith(term)) ? 200 : 0;
      const titleMatches =
        terms.filter((term) => title.includes(term)).length * 30;
      const active = activeAreas.has(candidate.area_id) ? 5 : 0;
      return {
        ...candidate,
        score: exact + prefix + titleMatches + active,
      };
    })
    .filter(Boolean)
    .sort(
      (left, right) =>
        right.score - left.score ||
        typeOrder(left.type) - typeOrder(right.type) ||
        compareText(left.title, right.title),
    )
    .slice(0, 30);
}

function typeOrder(type) {
  return { area: 0, node: 1, edge: 2 }[type] ?? 3;
}

function normalizeSearch(value) {
  return String(value ?? "")
    .trim()
    .normalize("NFKD")
    .replace(/[\u0300-\u036f]/g, "")
    .toLocaleLowerCase("en")
    .replace(/[^\p{L}\p{N}_-]+/gu, " ")
    .replace(/\s+/g, " ")
    .trim();
}
