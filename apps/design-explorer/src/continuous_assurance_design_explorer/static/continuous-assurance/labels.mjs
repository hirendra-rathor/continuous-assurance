// Ordinary Explorer labels; Reference retains the formal graph vocabulary.
export const NODE_KIND_LABELS = Object.freeze({
  facet: 'Topic', aspect: 'Section', 'facet-kind': 'Topic type', perspective: 'Perspective',
});
export function nodeKindLabel(kind) { return NODE_KIND_LABELS[kind] || kind; }
export function topicTypeLabel(kind) {
  const words = (kind || '').split(':').at(-1).replaceAll('-', ' ');
  return words ? words.charAt(0).toUpperCase() + words.slice(1) : 'Topic';
}
