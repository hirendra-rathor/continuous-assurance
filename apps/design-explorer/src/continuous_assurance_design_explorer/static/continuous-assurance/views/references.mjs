// Keep incoming typed-reference navigation in graph inspection, without
// treating references as authored relationship claims or adding canvas edges.
import { element } from '../dom.mjs';

export function referencedBy(payload) {
  const targets = new Set([payload.id, ...(payload.aspects || []).map(item => item.id)]);
  const sources = new Set((payload.connections || [])
    .filter(record => record.category === 'content-reference' && targets.has(record.reference.target))
    .map(record => record.reference.source));
  if (!sources.size && payload.complete) return null;
  const endpoints = new Map((payload.endpoints || []).map(item => [item.id, item]));
  return element('details', { className: 'map-source map-referenced-by' },
    element('summary', { text: `Referenced by (${payload.complete ? '' : 'at least '}${sources.size})` }),
    element('p', { text: 'Topics and sections that link to this topic.' }),
    element('ul', {}, [...sources].map(id => {
      const source = endpoints.get(id);
      return element('li', {}, source?.href
        ? element('a', { href: source.href, text: source.label })
        : element('code', { text: source?.label || id }));
    })),
    payload.complete ? null : element('p', { text: 'Related information is incomplete; more references may exist. See Diagnostics for details.' }));
}
