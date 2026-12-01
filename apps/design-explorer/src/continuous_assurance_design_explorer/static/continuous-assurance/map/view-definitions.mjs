// The map controls, links and saved views share these IDs in navigation order.
import { domainKindPalette } from './domain-palette.mjs';

const domainAreas = ['area:domain'];
const highLevelAreas = ['area:domain', 'area:architecture', 'area:subsystem-interfaces'];
const lowLevelAreas = ['area:architecture', 'area:subsystem-design', 'area:subsystem-interfaces', 'area:state-management'];
const verificationTargetAreas = ['area:domain', 'area:architecture', 'area:subsystem-design', 'area:subsystem-interfaces'];
const testKinds = ['verification:tests', 'verification:checking-capabilities'];
const sharedReleases = ['0.1.0', '0.2.0', '0.3.0', '0.4.0', '0.5.0', '0.5.1'];
const designReleases = [...sharedReleases, '0.5.2'];
const subsystemReleases = [...designReleases, '0.5.3'];
const releasesByArea = {
  'area:domain': [...sharedReleases, '0.6.0', '0.7.0', '0.7.1', '0.8.0', '0.9.0'],
  'area:architecture': [...designReleases, '0.6.0', '0.7.0', '0.8.0', '0.9.0'],
  'area:state-management': [...subsystemReleases, '0.5.4', '0.6.0', '0.7.0'],
  'area:subsystem-interfaces': [...subsystemReleases, '0.6.0', '0.7.0', '0.8.0'],
  'area:subsystem-design': [...subsystemReleases, '0.6.0', '0.7.0', '0.8.0'],
  'area:verification': ['0.6.0', '0.6.1', '0.6.2', '0.7.0', '0.7.1', '0.8.0'],
};

const architectureSupport = {
  requiredArea: 'area:architecture', areaLabel: 'Architecture',
  checkedAreas: new Set([...highLevelAreas, ...lowLevelAreas]),
};
const designView = {
  query: 'design', support: architectureSupport, capabilityActions: true, includeEmptyKinds: true,
  inspectorHint: 'Select a subject to read its capabilities and inspect the original connections. Selection keeps this design view in place.',
};

export const MAP_VIEWS = {
  domain: {
    title: 'Domain', context: 'Domain perspective', query: 'flag', areas: domainAreas,
    description: 'Explore the domain and the connections between its topics.',
    kindPalette: domainKindPalette, includeEmptyKinds: true,
    conceptDependency: { predicate: 'domain:builds-upon', label: 'builds upon' },
    support: { requiredArea: 'area:domain', areaLabel: 'Domain', checkedAreas: new Set(domainAreas) },
    inspectorTitle: 'Explore the domain',
    inspectorHint: 'Select a topic to explore its connections. Select an arrow to read the recorded relationship.',
  },
  'high-level': {
    ...designView, title: 'High-level design', context: 'System responsibilities', areas: highLevelAreas,
    description: 'System responsibilities and collaborations.', inspectorTitle: 'Explore high-level design',
  },
  'low-level': {
    ...designView, title: 'Low-level design', context: 'System internals', areas: lowLevelAreas,
    description: 'Components, capabilities, interfaces, and state across the system.', inspectorTitle: 'Explore system internals',
  },
  verification: {
    title: 'Verification', query: 'design', includeEmptyKinds: true,
    areas: [...verificationTargetAreas, 'area:verification'], defaultKinds: testKinds,
    excludedKinds: ['domain:purpose-and-scope'],
    targetClaims: { predicate: 'verification:targets-for-testing', sourceKinds: testKinds, targetAreas: verificationTargetAreas },
    support: { requiredArea: 'area:verification', areaLabel: 'Verification', checkedAreas: new Set(['area:verification']) },
    description: 'Select a test to read its intended targets. Choose topic types to show their connections in the design graph.',
    inspectorTitle: 'What do the tests target?',
    inspectorHint: 'Select a test to inspect its intended targets and find its source.',
  },
  explore: {
    title: 'Selected connections', label: 'Cross-cutting paths', query: 'design', capabilityActions: true,
    description: 'Choose a topic in the design graph. In Selected connections, select that topic to see its direct neighbors, or another topic to reveal its paths.',
  },
};

export function supportsAreaRelease(perspective) {
  return releasesByArea[perspective.area_id]?.includes(perspective.version) ?? false;
}

function availabilityReason(modeler, perspectives, support) {
  if (modeler?.id !== 'compact') return 'Guided views require a graph created with the Compact modeler. Use Cross-cutting paths to explore this graph.';
  if (!perspectives.some(node => node.area_id === support.requiredArea)) {
    return `${support.areaLabel} is unavailable in this snapshot. Explore the available topics.`;
  }
  const unsupported = perspectives.find(node => support.checkedAreas.has(node.area_id) && !supportsAreaRelease(node));
  if (unsupported) {
    const area = unsupported.area_id === support.requiredArea ? support.areaLabel : unsupported.label || unsupported.area_id.slice('area:'.length);
    const versions = new Intl.ListFormat('en', { type: 'disjunction' }).format(releasesByArea[unsupported.area_id]);
    return `This view supports Compact ${area} versions ${versions}. Use Cross-cutting paths to read this snapshot.`;
  }
  return null;
}

export function guidedViewAvailability(modeler, perspectives) {
  const reasons = {};
  for (const [mode, { support }] of Object.entries(MAP_VIEWS)) {
    if (support) reasons[mode] = availabilityReason(modeler, perspectives, support);
  }
  return reasons;
}
