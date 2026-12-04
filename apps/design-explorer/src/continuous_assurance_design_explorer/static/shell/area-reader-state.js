// Resolve reading locations against the loaded definition, preserving authored order.
export function readerSelection(definition, url) {
  const facets = definition?.facet_kinds || [];
  const facetId = url.searchParams.get("facet");
  const aspectId = url.searchParams.get("aspect");
  const requestedFacet = facetId
    ? facets.find(item => item.id === facetId)
    : facets.find(item => item.aspects.some(aspect => aspect.id === aspectId));
  const facet = requestedFacet || facets[0] || null;
  const aspect = facet?.aspects.find(item => item.id === aspectId) || null;
  let message = "";
  if (facetId && facet?.id !== facetId) {
    message = "The requested topic type is unavailable. Choose a topic type from the outline.";
  } else if (aspectId && !aspect) {
    message = "The requested section type does not belong to this topic. Its definition is shown from the beginning.";
  }
  return { facet, aspect: message ? null : aspect, message };
}

// Query encoding and parameter order do not identify a different reading location.
export function sameAreaLocation(first, second) {
  const normalize = value => {
    const url = new URL(value);
    url.searchParams.sort();
    return url.href;
  };
  return normalize(first) === normalize(second);
}

export function readerLocation(url, facetId, aspectId = null) {
  const result = new URL(url);
  for (const key of ["view", "graph", "document", "facet", "aspect"]) result.searchParams.delete(key);
  if (facetId) result.searchParams.set("facet", facetId);
  if (aspectId) result.searchParams.set("aspect", aspectId);
  result.hash = "";
  return result;
}
