// Index the closed fields of each captured Facet kind and their authored values.
// A null choice represents a Facet for which this snapshot records no value.
// These Compact names belong only to the Interfaces provider-selection policy.
const participantKind = 'architecture:architectural-participants';
const interfaceKind = 'subsystem-interfaces:interfaces';
const participantField = 'architecture:architectural-participants:role-and-scope/classifications';

export function classificationLabel(value) {
  return value.charAt(0).toUpperCase() + value.slice(1);
}

export function facetClassificationLabel(scene, facetId) {
  const fields = scene.classificationIndex.valuesByFacet.get(facetId);
  if (!fields) return '';
  const values = new Set();
  for (const choices of fields.values()) {
    for (const value of choices) if (value !== null) values.add(value);
  }
  return [...values].map(classificationLabel).join(' · ');
}

export function indexClassifications(scene) {
  const fieldsByKind = new Map(), valuesByFacet = new Map();
  for (const group of Object.values(scene.nodes)) {
    if (group.node_kind !== 'facet-kind') continue;
    for (const aspect of group.aspect_kinds || []) {
      for (const declared of aspect.classification_fields || []) {
        const id = aspect.id + '/' + declared.name;
        if (!fieldsByKind.has(group.facet_kind)) fieldsByKind.set(group.facet_kind, new Map());
        const fields = fieldsByKind.get(group.facet_kind);
        if (!fields.has(id)) fields.set(id, { id, aspect: aspect.id, name: declared.name, label: declared.label, counts: new Map() });
        const field = fields.get(id);
        for (const value of declared.values) if (!field.counts.has(value)) field.counts.set(value, 0);
      }
    }
  }
  for (const facet of Object.values(scene.nodes)) {
    if (facet.node_kind !== 'facet' || !fieldsByKind.has(facet.facet_kind)) continue;
    const children = scene.childrenByOwner[facet.id] || [];
    const byField = new Map();
    for (const field of fieldsByKind.get(facet.facet_kind).values()) {
      const values = new Set(children.filter(aspect => aspect.aspect_kind === field.aspect)
        .flatMap(aspect => aspect.classifications?.[field.name] || []));
      if (!values.size) values.add(null);
      byField.set(field.id, values);
      for (const value of values) field.counts.set(value, (field.counts.get(value) || 0) + 1);
    }
    valuesByFacet.set(facet.id, byField);
  }
  return { fieldsByKind, valuesByFacet };
}

export function fieldChoices(scene, field, mode, stepId) {
  const all = [...field.counts.keys()];
  const internalDefault = mode === 'high-level' && stepId === 'interfaces'
    && field.id === participantField && field.counts.has('internal');
  const recommended = internalDefault ? ['internal'] : all;
  const stored = scene.designOptions.classificationValues?.[field.id];
  const selected = Array.isArray(stored) ? all.filter(value => stored.includes(value)) : recommended;
  return { recommended, selected };
}

export function classificationSelection(scene, mode, stepId, kinds) {
  const { fieldsByKind, valuesByFacet } = scene.classificationIndex;
  const selected = new Map();
  let customized = false;
  for (const fields of fieldsByKind.values()) {
    for (const field of fields.values()) {
      const choices = fieldChoices(scene, field, mode, stepId);
      const values = new Set(choices.selected);
      if (values.size !== choices.recommended.length || choices.recommended.some(value => !values.has(value))) customized = true;
      if (values.size !== field.counts.size) selected.set(field.id, values);
    }
  }
  const matches = (facet, fieldId, included) => {
    const authored = valuesByFacet.get(facet)?.get(fieldId);
    return authored && [...authored].some(value => included.has(value));
  };
  const providerRoles = mode === 'high-level' && stepId === 'interfaces' && kinds.has(participantKind)
    ? selected.get(participantField) : undefined;
  function includesFacet(facet) {
    for (const field of fieldsByKind.get(facet.facet_kind)?.values() || []) {
      if (selected.has(field.id) && !matches(facet.id, field.id, selected.get(field.id))) return false;
    }
    if (providerRoles && facet.facet_kind === interfaceKind) {
      return (scene.interfaceProviders.get(facet.id) || []).some(id => matches(id, participantField, providerRoles));
    }
    return true;
  }
  return { customized, includesFacet, providerFilterActive: Boolean(providerRoles) };
}
