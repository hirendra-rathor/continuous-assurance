// Reading questions select existing kinds without changing their meaning.
import { MAP_VIEWS } from './view-definitions.mjs';

const purpose = 'domain:purpose-and-scope';
const concepts = 'domain:domain-concepts';
const participants = 'domain:domain-participants';
const capabilities = 'domain:required-capabilities';
const intentions = 'domain:intentions';
const rules = 'domain:domain-rules';

export const DOMAIN_STEPS = [
  { id: 'purpose', label: 'Purpose', question: 'Why does this system exist, and whom does it serve?',
    primaryKind: purpose, kinds: [purpose] },
  { id: 'concepts', label: 'Concepts', question: 'What things does the system deal with?',
    primaryKind: concepts, kinds: [purpose, concepts] },
  { id: 'participants', label: 'Participants', question: 'Who is involved, and how do they relate to those things?',
    primaryKind: participants, kinds: [purpose, concepts, participants] },
  { id: 'capabilities', label: 'Capabilities', question: 'What useful work does the system offer, and who contributes to it?',
    primaryKind: capabilities, kinds: [purpose, participants, capabilities] },
  { id: 'intentions', label: 'Intentions', question: 'What outcomes are sought, and who has a stake in them?',
    primaryKind: intentions, kinds: [purpose, participants, intentions] },
  { id: 'rules', label: 'Rules', question: 'What rules apply, and what outcomes do they protect?',
    primaryKind: rules, kinds: [purpose, participants, intentions, rules] },
];

const context = 'architecture:system-context';
const architecturalParticipants = 'architecture:architectural-participants';
const runtime = 'architecture:runtime-units';
const interfaces = 'subsystem-interfaces:interfaces';
const exchanges = 'subsystem-interfaces:exchanges';
const components = 'subsystem-design:components';
const localCapabilities = 'subsystem-design:local-capabilities';
const state = 'state-management:state-elements';
const configuration = 'subsystem-design:configuration-controls';

export const READING_STEPS = {
  domain: DOMAIN_STEPS,
  'high-level': [
    { id: 'context', label: 'Context', question: 'What system are we looking at, and what purpose does it serve?',
      primaryKind: context, kinds: [purpose, context] },
    { id: 'participants', label: 'Participants', question: 'Who participates inside and around that system boundary?',
      primaryKind: architecturalParticipants, kinds: [context, architecturalParticipants] },
    { id: 'responsibilities', label: 'Responsibilities', question: 'Which required capabilities are assigned to which participants?',
      primaryKind: capabilities, kinds: [architecturalParticipants, capabilities] },
    { id: 'interfaces', label: 'Interfaces', question: 'Through which boundaries do participants collaborate?',
      primaryKind: interfaces, kinds: [architecturalParticipants, interfaces] },
    { id: 'exchanges', label: 'Exchanges', question: 'What work or information crosses each interface?',
      primaryKind: exchanges, kinds: [interfaces, exchanges] },
    { id: 'runtime', label: 'Runtime', question: 'Where do the participants’ responsibilities execute?',
      primaryKind: runtime, kinds: [architecturalParticipants, runtime] },
  ],
  'low-level': [
    { id: 'components', label: 'Components', question: 'Which components realize the architectural responsibilities?',
      primaryKind: components, kinds: [architecturalParticipants, components] },
    { id: 'local-capabilities', label: 'Local capabilities', question: 'What useful work does each component offer?',
      primaryKind: localCapabilities, kinds: [components, localCapabilities] },
    { id: 'exchanges', label: 'Exchanges', question: 'Which local capabilities contribute to the exchanges?',
      primaryKind: exchanges, kinds: [localCapabilities, exchanges] },
    { id: 'state', label: 'State', question: 'What state does that local work read, change, or rely on?',
      primaryKind: state, kinds: [localCapabilities, state] },
    { id: 'configuration', label: 'Configuration', question: 'Which settings affect the conditions or results of that work?',
      primaryKind: configuration, kinds: [localCapabilities, configuration] },
  ],
};

export function stepFor(mode, id) {
  const steps = READING_STEPS[mode];
  return steps?.find(step => step.id === id) || steps?.[0];
}

export function readingStep(scene, mode = scene.designView) {
  return stepFor(mode, scene.readingSteps?.[mode]);
}

export function readingQuestion(scene, step) {
  if (scene.designView === 'domain' && step.id === 'capabilities' && scene.predicateLabels?.['domain:requires-capability']) {
    return 'What capabilities does the system offer, and who needs them?';
  }
  return step.question;
}

export function designStateKey(scene, mode = scene.designView) {
  const step = readingStep(scene, mode);
  return step ? `${mode}:${step.id}` : mode;
}

export function kindSelectionCustomized(selection, recommendedKinds) {
  if (selection.classificationsCustomized) return true;
  const recommended = new Set(recommendedKinds);
  return selection.choices.some(kind => selection.kinds.has(kind.id) !== recommended.has(kind.id));
}

export function readingStepCustomized(scene, selection) {
  return kindSelectionCustomized(selection, readingStep(scene).kinds);
}

export function readingStepGuidance(scene, selection) {
  const step = readingStep(scene);
  if (!selection.kinds.has(step.primaryKind)) {
    return 'The primary kind for this step is hidden. Enable it in Topic types or reset this step.';
  }
  if (!selection.choices.some(kind => kind.id === step.primaryKind && kind.count > 0)) {
    return 'No topics of this step’s primary type have been discovered.';
  }
  if (selection.providerFilterActive) {
    return 'Interfaces appear when a recorded provider matches the selected participant classifications.';
  }
  if (step.primaryKind === concepts && [...selection.claims].some(id => scene.claims[id].predicate === MAP_VIEWS.domain.conceptDependency.predicate)) {
    return 'Follow a “builds upon” arrow from a concept to one that helps define it. Select the arrow to read the explanation and its evidence.';
  }
  return '';
}
