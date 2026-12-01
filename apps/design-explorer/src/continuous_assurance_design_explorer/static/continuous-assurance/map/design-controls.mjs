// Guided entry points keep scope changes explicit while reusing map inspection.
import { element as el } from '../dom.mjs';
import { action } from './inspector.mjs';
import { offeredCapabilityRelation, PARTICIPANT } from './design-views.mjs';
import { MAP_VIEWS } from './view-definitions.mjs';
import { READING_STEPS, readingQuestion, readingStep, readingStepCustomized, kindSelectionCustomized, readingStepGuidance } from './reading-steps.mjs';
import { facetFor } from './model.mjs';
import { classificationLabel, fieldChoices } from './classification-filters.mjs';
import { comparePerspectives } from './layout.mjs';
import { areaPalette } from '/assets/semantic-model/palette.js';

function resetControl(view, label, focusSelector) {
  view.resetControl = action(label, () => {
    view.resetDesign();
    view.designControls.querySelector(focusSelector).focus();
  });
  return view.resetControl;
}

function renderReadingSteps(view) {
  const definitions = READING_STEPS[view.scene.designView];
  const current = readingStep(view.scene);
  const steps = el('ol', { className: 'map-reading-steps' }, ...definitions.map((step, i) =>
    el('li', {}, action(`${i + 1}. ${step.label}`, () => view.setReadingStep(step.id), {
      dataset: { mapFocus: `reading-step:${step.id}` },
      attrs: { 'aria-current': step === current ? 'step' : null, 'aria-pressed': step === current, title: readingQuestion(view.scene, step) },
    }))));
  const reset = resetControl(view, 'Reset this step', '[aria-current="step"]');
  view.designControls.append(el('nav', { className: 'map-step-row', attrs: { 'aria-label': `${MAP_VIEWS[view.scene.designView].title} reading steps` } }, steps, reset),
    el('p', { className: 'map-reading-question', text: readingQuestion(view.scene, current), attrs: { role: 'status' } }));
  view.stepCustomized = readingStepCustomized(view.scene, view.designSelection);
  const guidance = readingStepGuidance(view.scene, view.designSelection);
  if (guidance) view.designControls.append(el('p', { className: 'map-reading-guidance', text: guidance, attrs: { role: 'status' } }));
}

export function renderDesignControls(view) {
  const { scene, designControls } = view;
  const reasons = scene.viewAvailability;
  const definition = MAP_VIEWS[scene.designView];
  view.resetControl = null;
  designControls.replaceChildren(el('nav', { className: 'map-design-choices', attrs: { 'aria-label': 'Design graph views' } },
    ...Object.entries(MAP_VIEWS).map(([mode, { title, label = title }]) =>
      action(label, () => view.setDesign(mode), { dataset: { mapFocus: `design:${mode}` },
        attrs: { 'aria-pressed': scene.designView === mode, disabled: reasons[mode] ? true : null, title: reasons[mode] } }))));
  const guidedReasons = Object.values(reasons);
  const description = scene.designView === 'explore' && guidedReasons.every(Boolean)
    ? [...new Set(guidedReasons)].join(' ') : definition.description;
  if (scene.designView === 'explore') designControls.append(el('p', { className: 'map-design-description', text: description }));
  if (scene.designView === 'explore') return;
  if (READING_STEPS[scene.designView]) renderReadingSteps(view);
  else {
    const reset = resetControl(view, 'Reset view', '[aria-pressed="true"]');
    view.stepCustomized = kindSelectionCustomized(view.designSelection, definition.defaultKinds);
    designControls.append(el('div', { className: 'map-step-row' },
      el('p', { className: 'map-design-description', text: description }), reset));
  }
  const { facets, available, selectedKindCount } = view.designSelection;
  const hiddenByKind = available - selectedKindCount;
  const hiddenByClassification = selectedKindCount - facets.size;
  const counts = [`${facets.size} of ${available} topics shown`];
  if (hiddenByKind) counts.push(`${hiddenByKind} hidden by topic type filters`);
  if (hiddenByClassification) counts.push(`${hiddenByClassification} hidden by classification filters`);
  const coverage = counts.join(' · ') + '.';
  designControls.append(el('p', { className: 'map-design-coverage', attrs: { role: 'status' }, text: coverage }));
}

export function renderDesignKinds(view) {
  const { left, designSelection } = view;
  const choices = [...designSelection.choices].sort((a, b) => comparePerspectives(a.perspective, b.perspective, view.order));
  const selected = designSelection.kinds;
  left.append(el('h2', { text: 'Topic types' }));
  const groups = new Map();
  for (const kind of choices) {
    const owner = kind.perspective;
    if (!groups.has(owner.id)) {
      const group = el('fieldset', { className: 'map-design-kinds' }, el('legend', { text: owner.label }));
      group.style.setProperty('--area-stroke', areaPalette(Math.max(0, view.order.indexOf(owner.area_id)), owner.area_id).stroke);
      groups.set(owner.id, group); left.append(group);
    }
    const input = el('input', { type: 'checkbox', attrs: { 'aria-label': `Show ${kind.label}` },
      dataset: { mapFocus: `design-kind:${kind.id}`, facetKind: kind.id } });
    input.checked = selected.has(kind.id);
    input.addEventListener('change', () => {
      const next = new Set(selected);
      if (input.checked) next.add(kind.id); else next.delete(kind.id);
      view.setDesignKinds([...next]);
    });
    const name = el('span', {}, el('span', { className: 'map-kind-name', text: kind.label }));
    if (kind.id === readingStep(view.scene)?.primaryKind) {
      name.append(el('span', { className: 'map-reading-kind-marker', text: 'This step' }));
      input.setAttribute('aria-description', 'Primary topic type for this reading step.');
    }
    const label = el('label', {}, input, name, el('small', { text: String(kind.count) }));
    if (designSelection.kindPalette) label.style.setProperty('--area-stroke', designSelection.kindPalette(kind.id).stroke);
    groups.get(owner.id).append(label);
    if (input.checked) {
      for (const field of view.scene.classificationIndex.fieldsByKind.get(kind.id)?.values() || []) {
        groups.get(owner.id).append(classificationControls(view, kind, field));
      }
    }
  }
}

function classificationControls(view, kind, field) {
  const { scene } = view;
  const { recommended, selected } = fieldChoices(scene, field, scene.designView, readingStep(scene)?.id);
  const group = el('fieldset', { className: 'map-classification-values' }, el('legend', { text: field.label }));
  for (const [value, count] of field.counts) {
    const label = value === null ? 'Not recorded' : classificationLabel(value);
    const input = el('input', { type: 'checkbox', attrs: { 'aria-label': [kind.label, field.label, label].join(', ') },
      dataset: { mapFocus: JSON.stringify([field.id, value]), classificationField: field.id } });
    input.checked = selected.includes(value);
    input.addEventListener('change', () => {
      const next = new Set(selected);
      if (input.checked) next.add(value); else next.delete(value);
      const atDefault = next.size === recommended.length && recommended.every(option => next.has(option));
      view.setClassification(field.id, atDefault ? null : [...next]);
    });
    group.append(el('label', {}, input, el('span', { text: label }), el('small', { text: String(count) })));
  }
  return group;
}

export function renderDesignActions(view) {
  const { scene, inspector } = view;
  const facet = scene.selected?.type === 'node' ? facetFor(scene, scene.selected.id) : null;
  if (!facet) return;
  if (!MAP_VIEWS[scene.designView].capabilityActions || scene.viewAvailability['high-level']) return;
  const actions = el('section', { className: 'map-design-inspect', attrs: { 'aria-label': 'Design exploration' } });
  const offering = offeredCapabilityRelation(scene);
  const predicates = facet.facet_kind === PARTICIPANT ? ['architecture:allocates-capability']
    : facet.facet_kind === 'subsystem-design:components' ? [offering.predicate] : [];
  const related = new Map();
  for (const claim of Object.values(scene.claims)) {
    if (!predicates.includes(claim.predicate)) continue;
    const source = facetFor(scene, claim.source), target = facetFor(scene, claim.target);
    if (source?.id === facet.id && facet.facet_kind === PARTICIPANT && target) related.set(target.id, target);
    if (facet.facet_kind !== PARTICIPANT && facetFor(scene, claim[offering.component])?.id === facet.id) {
      const capability = facetFor(scene, claim[offering.capability]);
      if (capability) related.set(capability.id, capability);
    }
  }
  if (predicates.length) actions.append(el('h3', { text: facet.facet_kind === PARTICIPANT ? 'Assigned capabilities' : 'Offered capabilities' }),
    related.size ? el('div', { className: 'map-actions' }, ...[...related.values()].map(node => action(node.label, () => view.show(node.id))))
      : el('p', { text: 'No capability connections are recorded for this subject in the available graph.' }));
  if (predicates.length) inspector.prepend(actions);
}
