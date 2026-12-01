// Both canvas extremes leave the divider reachable. A narrow screen stacks the
// same two viewports, so the drag axis and keyboard controls change together.
export function createMapSplitter(current, resize) {
  const grip = document.createElement('div');
  grip.className = 'design-explorer-pane-divider map-canvas-divider';
  grip.tabIndex = 0;
  grip.setAttribute('role', 'separator');
  grip.setAttribute('aria-label', 'Resize graph canvases');
  grip.setAttribute('aria-controls', 'systemMapCanvas selectedConnectionsCanvas');
  grip.setAttribute('aria-valuemin', '0');
  grip.setAttribute('aria-valuemax', '100');
  grip.title = 'Drag or use the arrow keys to resize the canvases. Press Enter to restore the split.';
  const stacked = matchMedia('(max-width: 750px)');
  const orient = () => grip.setAttribute('aria-orientation', stacked.matches ? 'horizontal' : 'vertical');
  orient();
  stacked.addEventListener('change', orient);
  window.addEventListener('pagehide', () => stacked.removeEventListener('change', orient), { once: true });

  const change = value => {
    const ratio = Math.max(0, Math.min(100, Math.round(value)));
    if (ratio !== current()) resize(ratio);
  };
  grip.addEventListener('pointerdown', event => {
    if (event.button !== 0 || !event.isPrimary) return;
    event.preventDefault();
    grip.focus({ preventScroll: true });
    grip.setPointerCapture(event.pointerId);
  });
  grip.addEventListener('pointermove', event => {
    if (!grip.hasPointerCapture(event.pointerId)) return;
    const box = grip.parentElement.getBoundingClientRect();
    const available = stacked.matches ? box.height - grip.offsetHeight : box.width - grip.offsetWidth;
    const offset = stacked.matches ? event.clientY - box.top - grip.offsetHeight / 2 : event.clientX - box.left - grip.offsetWidth / 2;
    if (available > 0) change(100 * offset / available);
  });
  grip.addEventListener('keydown', event => {
    if (event.altKey || event.ctrlKey || event.metaKey || event.shiftKey) return;
    const values = { Home: 0, End: 100, Enter: 40,
      [stacked.matches ? 'ArrowUp' : 'ArrowLeft']: current() - 5,
      [stacked.matches ? 'ArrowDown' : 'ArrowRight']: current() + 5 };
    if (!Object.hasOwn(values, event.key)) return;
    event.preventDefault();
    change(values[event.key]);
  });
  grip.addEventListener('dblclick', () => change(40));
  return grip;
}
