import { areaPalette } from '../../semantic-model/palette.js';

// Colors identify Compact Domain kinds across snapshots and filters.
const paletteIndex = new Map([
  ['domain:purpose-and-scope', 0],     // teal
  ['domain:intentions', 2],             // violet
  ['domain:domain-concepts', 1],        // blue
  ['domain:domain-participants', 3],    // amber
  ['domain:required-capabilities', 4],  // green
  ['domain:domain-rules', 5],           // rose
]);

export function domainKindPalette(kind) {
  const index = paletteIndex.get(kind);
  return index === undefined ? { fill: 'var(--design-explorer-unknown-fill)', stroke: 'var(--design-explorer-unknown-stroke)' } : areaPalette(index);
}
