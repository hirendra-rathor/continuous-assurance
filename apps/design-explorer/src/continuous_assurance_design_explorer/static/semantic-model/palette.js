// Domain kinds reuse these swatches. Known areas keep their color in partial
// snapshots and when their configured navigation order changes.
const palettes = [
  {
    fill: "var(--design-explorer-area-0-fill)",
    stroke: "var(--design-explorer-area-0-stroke)",
    frame: "rgb(15 118 110 / 7%)",
  },
  {
    fill: "var(--design-explorer-area-1-fill)",
    stroke: "var(--design-explorer-area-1-stroke)",
    frame: "rgb(53 104 173 / 7%)",
  },
  {
    fill: "var(--design-explorer-area-2-fill)",
    stroke: "var(--design-explorer-area-2-stroke)",
    frame: "rgb(121 83 165 / 7%)",
  },
  {
    fill: "var(--design-explorer-area-3-fill)",
    stroke: "var(--design-explorer-area-3-stroke)",
    frame: "rgb(164 94 12 / 7%)",
  },
  {
    fill: "var(--design-explorer-area-4-fill)",
    stroke: "var(--design-explorer-area-4-stroke)",
    frame: "rgb(70 122 59 / 7%)",
  },
  {
    fill: "var(--design-explorer-area-5-fill)",
    stroke: "var(--design-explorer-area-5-stroke)",
    frame: "rgb(168 63 100 / 7%)",
  },
];

const areaColors = ['area:domain', 'area:architecture', 'area:subsystem-design',
  'area:subsystem-interfaces', 'area:state-management', 'area:verification'];
const neutral = { fill: 'var(--design-explorer-panel-soft)', stroke: 'var(--design-explorer-muted)', frame: 'rgb(88 106 124 / 7%)' };

export function areaPalette(index, areaId) {
  const known = areaColors.indexOf(areaId);
  if (areaId && known < 0) return neutral;
  return palettes[known < 0 ? Math.abs(Number(index) || 0) % palettes.length : known];
}
