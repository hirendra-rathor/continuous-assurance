import { nodeKindLabel } from '../labels.mjs';
import { svgEl } from '/assets/semantic-model/dom.js';
import { activate, renderFacetFrame } from '/assets/semantic-model/facet_frame.js';
import { truncate } from '/assets/semantic-model/layout_primitives.js';
import { areaPalette } from '/assets/semantic-model/palette.js';
import { applyViewBox, panViewBox, zoomViewBox } from '/graph-core/viewport.js';
import { children, facetFor, perspectiveOf, discoveryLabel, summaryLabel, subjectLabel, groupId } from './model.mjs';
import { boundsFor, fitBounds, layoutScene } from './layout.mjs';
import { connectionScene, layoutConnections, revealedEdges } from './selected-connections.mjs';
import { selectionEmphasis } from './emphasis.mjs';
import { DESIGN_HEADER_HEIGHT, layoutDesign } from './design-layout.mjs';
import { PARTICIPANT } from './design-views.mjs';
import { facetClassificationLabel } from './classification-filters.mjs';
import { forceGeometry, placeLabel } from './force-layout.mjs';
import { captureFocus, restoreFocus } from './focus.mjs';
import { designStateKey, readingStep } from './reading-steps.mjs';

// Fit focused titles using the rendered font, including unusually wide glyphs.
// The full title remains available through the card's tooltip and accessible name.
function fitTitle(label, title, width) {
  label.textContent = title;
  if (label.getComputedTextLength() <= width) return;
  let low = 1, high = title.length;
  while (low < high) {
    const length = Math.ceil((low + high) / 2);
    label.textContent = truncate(title, length);
    if (label.getComputedTextLength() <= width) low = length;
    else high = length - 1;
  }
  label.textContent = truncate(title, low);
}

function wrapDesignTitle(label, title, width) {
  const words = title.split(/\s+/); let line = '', rest = '';
  for (let i = 0; i < words.length; i++) {
    label.textContent = line ? `${line} ${words[i]}` : words[i];
    if (line && label.getComputedTextLength() > width) { rest = words.slice(i).join(' '); break; }
    line = label.textContent;
  }
  fitTitle(label, line, width); const first = label.textContent;
  fitTitle(label, rest, width); const second = label.textContent;
  label.textContent = '';
  for (const [i, text] of [first, second].entries()) if (text) {
    const span = svgEl('tspan', { x: 14, y: 41 + i * 20 }); span.textContent = text; label.append(span);
  }
}

function updateEdgeLabel({ group, path, label, leader, onSelectedPath }) {
  const visibility = onSelectedPath || path.classList.contains('selected') || group.matches(':hover, :focus-within') ? 'visible' : 'hidden';
  label.setAttribute('visibility', visibility);
  leader?.setAttribute('visibility', visibility);
}

export class MapCanvas {
  constructor(svg, scene, order, actions, connections = false) {
    Object.assign(this, { svg, scene, order, actions, connections });
    this.svg.addEventListener('wheel', event => {
      if (!this.layout || !this.viewBox || event.metaKey || event.ctrlKey || event.altKey) return;
      event.preventDefault();
      this.viewBox = zoomViewBox(this.viewBox, event, svg, this.layout.bounds,
        { sensitivity: 0.002, minimumWidth: 250, maximumScale: 4 });
      this.applyManualCamera();
    }, { passive: false });
    svg.addEventListener('pointerdown', event => {
      if (event.metaKey || event.ctrlKey || event.altKey || event.shiftKey) return;
      if (!this.layout || !this.viewBox || event.button !== 0 || !event.isPrimary || event.target.closest('[role="button"],a')) return;
      this.drag = { pointerId: event.pointerId, clearOnClick: event.target === svg, moved: false,
        clientX: event.clientX, clientY: event.clientY, box: { ...this.viewBox } };
      svg.setPointerCapture(event.pointerId);
    });
    svg.addEventListener('pointermove', event => {
      if (this.drag?.pointerId !== event.pointerId) return;
      if (Math.hypot(event.clientX - this.drag.clientX, event.clientY - this.drag.clientY) >= 5) this.drag.moved = true;
      if (!this.drag.moved) return;
      this.viewBox = panViewBox(svg, this.drag, event); this.applyManualCamera();
    });
    const release = event => {
      if (this.drag?.pointerId !== event.pointerId) return;
      const { clientX, clientY, moved, clearOnClick } = this.drag;
      this.drag = null;
      if (event.type === 'pointerup' && clearOnClick && !moved && Math.hypot(event.clientX - clientX, event.clientY - clientY) < 5) {
        actions.clear(svg);
      }
      actions.flush();
    };
    svg.addEventListener('pointerup', release);
    svg.addEventListener('pointercancel', release);
    svg.addEventListener('lostpointercapture', release);
    svg.addEventListener('keydown', event => {
      if (event.target !== svg || !this.layout || !this.viewBox || event.metaKey || event.ctrlKey || event.altKey) return;
      const delta = this.viewBox.width / 10;
      const offsets = { ArrowLeft: [-delta, 0], ArrowRight: [delta, 0], ArrowUp: [0, -delta], ArrowDown: [0, delta] };
      if (offsets[event.key]) {
        event.preventDefault(); this.viewBox.x += offsets[event.key][0]; this.viewBox.y += offsets[event.key][1]; this.applyManualCamera();
      } else if (event.key.toLowerCase() === 'f') { event.preventDefault(); this.fit(); }
      else if (['+', '=', '-'].includes(event.key)) { event.preventDefault(); this.zoom(event.key === '-' ? 1.25 : .8); }
    });
    this.viewportSizes = new Map();
    this.resize = new ResizeObserver(() => this.resizeViewport());
    this.resize.observe(svg);
    window.addEventListener('pagehide', () => this.resize.disconnect(), { once: true });
  }

  renderBand(node, box, palette, backgrounds, controls) {
    const band = svgEl('g', { class: 'map-perspective-band', 'data-perspective-id': node.id });
    band.append(svgEl('rect', { x: box.x, y: box.y, width: box.width, height: box.height,
      rx: 8, fill: palette.fill, stroke: palette.stroke, 'fill-opacity': .45 }));
    backgrounds.append(band);
    const label = svgEl('text', { x: 16, y: box.y + 34, class: 'map-band-label' });
    label.textContent = node.label;
    const count = svgEl('text', { x: 16, y: box.y + 57, class: 'map-band-count' });
    count.textContent = `${box.count} topic${box.count === 1 ? '' : 's'} in focus`;
    const version = svgEl('text', { x: 16, y: box.y + 78, class: 'map-band-count' });
    version.textContent = node.version || '';
    controls.append(label, count, version);
  }

  get viewportKey() { return this.connections ? (this.scene.designView === 'explore' ? 'connectionViewBox' : 'designViewBox') : 'viewBox'; }
  get viewBox() { return this.scene[this.viewportKey]; }
  set viewBox(value) { this.scene[this.viewportKey] = value; }

  get sizeKey() { return this.connections ? designStateKey(this.scene) : 'overview'; }

  resizeViewport() {
    if (!this.layout) return;
    const { width, height } = this.svg.getBoundingClientRect();
    if (!(width > 0 && height > 0)) return;
    const previous = this.viewportSizes.get(this.sizeKey);
    if (!this.viewBox || this.viewBox.fitted && (width !== previous?.width || height !== previous?.height)) {
      if (this.layout.nodes.length) this.fit();
      return;
    }
    // Manual cameras, including those saved before fit tracking, keep their
    // center and pixel scale. Each reading step has its own previous pane size.
    if (!previous || width !== previous.width || height !== previous.height) {
      this.viewportSizes.set(this.sizeKey, { width, height });
      const box = this.viewBox;
      const nextWidth = previous && width !== previous.width ? box.width * (width / previous.width) : box.width;
      const nextHeight = nextWidth * height / width;
      this.viewBox = { x: box.x + (box.width - nextWidth) / 2, y: box.y + (box.height - nextHeight) / 2,
        width: nextWidth, height: nextHeight };
    }
    this.apply();
  }

  applyManualCamera() {
    this.viewBox.fitted = false;
    this.apply();
  }

  apply() { applyViewBox(this.svg, this.viewBox); this.actions.save(); }
  fit() {
    if (!this.layout) return;
    const rect = this.svg.getBoundingClientRect();
    if (!(rect.width > 0 && rect.height > 0)) return;
    this.viewportSizes.set(this.sizeKey, { width: rect.width, height: rect.height });
    this.viewBox = { ...fitBounds(this.layout.bounds, rect.width, rect.height), fitted: true };
    this.apply();
  }
  readable(id) {
    if (!this.layout?.guided) return;
    const node = this.layout.nodes.find(node => node.id === (facetFor(this.scene, id)?.id || id))
      || this.layout.nodes.find(node => node.facet_kind === PARTICIPANT)
      || this.layout.nodes.find(node => node.node_kind === 'facet');
    const box = this.layout.boxes.get(node?.id), rect = this.svg.getBoundingClientRect();
    if (!box || !(rect.width > 0 && rect.height > 0)) return;
    this.viewportSizes.set(this.sizeKey, { width: rect.width, height: rect.height });
    this.viewBox = { x: Math.max(this.layout.bounds.x - 24, box.x - 24),
      y: Math.max(this.layout.bounds.y - 24, box.y - 76), width: rect.width / .9, height: rect.height / .9 };
    this.applyManualCamera();
  }
  zoom(factor) {
    if (!this.viewBox) return;
    const box = this.viewBox;
    this.viewBox = { x: box.x + box.width * (1 - factor) / 2, y: box.y + box.height * (1 - factor) / 2,
      width: box.width * factor, height: box.height * factor }; this.applyManualCamera();
  }
  focus(id) {
    const box = this.layout?.boxes.get(id);
    if (!box || !this.viewBox) return;
    const ratio = this.viewBox.height / this.viewBox.width;
    this.viewBox.width = Math.max(box.width + 120, Math.min(this.viewBox.width, 1000));
    this.viewBox.height = this.viewBox.width * ratio;
    this.viewBox.x = box.x + box.width / 2 - this.viewBox.width / 2;
    this.viewBox.y = box.y + Math.min(box.height / 2, 160) - this.viewBox.height / 2;
    this.applyManualCamera();
  }

  updateSelection() {
    const inspected = this.scene.selected;
    const selected = inspected?.type === 'node' && this.scene.nodes[inspected.id]?.node_kind === 'aspect'
      ? { ...inspected, id: this.scene.nodes[inspected.id].owner } : inspected;
    const exploring = this.connections && this.scene.designView === 'explore';
    const revealed = exploring ? new Set([this.scene.connectionRoot, ...this.scene.revealedPaths.map(([id]) => id)]) : null;
    const emphasis = this.connections && !exploring ? selectionEmphasis(this.layout, selected) : null;
    for (const { id, node, controls, button } of this.nodeControls || []) {
      const active = !this.connections && selected?.viewport === 'connections'
        ? this.scene.connectionRoot === id : selected?.type === 'node' && selected.id === id;
      const muted = exploring ? !revealed.has(this.layout?.boxes.get(id)?.facet) : Boolean(emphasis && !emphasis.nodes.has(id));
      node.classList.toggle('selected', active);
      node.classList.toggle('muted', muted);
      node.classList.toggle('highlighted', this.connections && node.classList.contains('map-facet') && !active);
      node.classList.toggle('connection-root', this.connections && this.scene.designView === 'explore' && id === this.scene.connectionRoot);
      controls?.classList.toggle('muted', muted);
      if (exploring && id === this.scene.connectionRoot) button.removeAttribute('aria-pressed');
      else button.setAttribute('aria-pressed', String(exploring && this.scene.nodes[id]?.node_kind === 'facet' ? !muted : active));
    }
    for (const control of this.edgeControls || []) {
      control.path.classList.toggle('selected', selected?.type === 'edge' && selected.id === control.id);
      const muted = Boolean(emphasis && !emphasis.edges.has(control.id));
      control.path.classList.toggle('muted', muted);
      control.onSelectedPath = exploring || Boolean(emphasis) && !muted;
      updateEdgeLabel(control);
    }
  }

  draw(reachability = null) {
    const previousFocus = captureFocus(this.svg);
    const scene = this.connections ? connectionScene(this.scene, reachability) : this.scene;
    this.layout = this.connections ? (reachability?.mode ? layoutDesign(scene, reachability) : layoutConnections(scene, this.order, reachability)) : layoutScene(scene, this.order);
    const { nodes, boxes } = this.layout;
    this.drawingScene = scene;
    this.nodeControls = [];
    this.svg.replaceChildren();
    const markerId = `${this.svg.id}-arrow`;
    if (this.connections) {
      const defs = svgEl('defs');
      const marker = svgEl('marker', { id: markerId, viewBox: '0 0 10 10', refX: 9, refY: 5,
        markerUnits: 'userSpaceOnUse', markerWidth: 14, markerHeight: 14, orient: 'auto-start-reverse' });
      marker.append(svgEl('path', { d: 'M0 0 L10 5 L0 10 z', fill: '#748294' })); defs.append(marker); this.svg.append(defs);
    }
    const backgrounds = svgEl('g'), paths = svgEl('g'), controls = svgEl('g'), labels = svgEl('g');
    this.svg.append(backgrounds, paths, controls, labels);
    for (const node of nodes) {
      const box = boxes.get(node.id);
      const perspective = scene.nodes[perspectiveOf(scene, node.id)];
      const palette = reachability?.kindPalette?.(scene.nodes[box.facet]?.facet_kind)
        ?? areaPalette(Math.max(0, this.order.indexOf(perspective?.area_id)), perspective?.area_id);
      if (this.connections && node.node_kind === 'perspective') {
        this.renderBand(node, box, palette, backgrounds, controls);
      } else {
        const description = discoveryLabel(scene, node);
        const kicker = this.connections && node.node_kind === 'facet'
          ? scene.nodes[groupId(node.owner, node.facet_kind)]?.label || node.facet_kind : description;
        const isRoot = this.connections && !reachability?.mode && node.id === this.scene.connectionRoot;
        const isPrimary = Boolean(reachability?.mode) && node.facet_kind === readingStep(scene, reachability.mode)?.primaryKind;
        const rootLabel = 'Connection root';
        const frame = renderFacetFrame(node, box, box, { palette,
          collapsed: !scene.expanded.includes(node.id),
          kicker: isRoot ? `${rootLabel} · ${kicker}` : this.layout.force && !isPrimary ? `${perspective?.label} · ${kicker}` : kicker,
          inspectLabel: isRoot ? `Show directly connected topics for ${node.label} · ${rootLabel}`
            : this.connections && !reachability?.mode ? `Toggle paths to ${node.label}` : `Inspect ${nodeKindLabel(node.node_kind).toLowerCase()}: ${node.label}`,
          onSelect: () => this.actions.select(node.id), onToggle: node.node_kind === 'facet' ? null : () => this.actions.toggle(node.id) });
        if (isPrimary) {
          frame.background.classList.add('map-reading-primary');
          frame.background.append(svgEl('path', { class: 'map-reading-primary-strip',
            d: `M6 10V${DESIGN_HEADER_HEIGHT - 10}`, 'aria-hidden': 'true' }));
          const header = frame.controls.querySelector('[data-facet-header]');
          header.setAttribute('aria-description', 'Primary topic type for this reading step.');
          const marker = svgEl('text', { class: 'map-reading-primary-label', x: box.width - 14, y: 19, 'text-anchor': 'end' });
          marker.textContent = 'This step'; header.append(marker);
        }
        const classification = reachability?.mode && node.node_kind === 'facet'
          ? facetClassificationLabel(scene, node.id) : '';
        if (classification) {
          const header = frame.controls.querySelector('[data-facet-header]');
          const caption = svgEl('text', { class: 'node-kicker map-classification-label', x: 14, y: DESIGN_HEADER_HEIGHT - 7 });
          caption.textContent = classification;
          header.append(caption);
          header.setAttribute('aria-description', [header.getAttribute('aria-description'), classification].filter(Boolean).join(' '));
        }
        const tooltip = svgEl('title'); tooltip.textContent = [node.label, description, classification].filter(Boolean).join('\n');
        frame.controls.prepend(tooltip);
        frame.background.classList.add(`map-${node.node_kind}`);
        frame.controls.classList.add(`map-${node.node_kind}-controls`);
        this.nodeControls.push({ id: node.id, node: frame.background, controls: frame.controls,
          button: frame.controls.querySelector('[data-facet-header]') });
        backgrounds.append(frame.background); controls.append(frame.controls);
        if (classification) fitTitle(frame.controls.querySelector('.map-classification-label'), classification, box.width - 28);
        if (isPrimary) fitTitle(frame.controls.querySelector('.node-kicker'), kicker, box.width - 94);
        if (reachability?.mode) wrapDesignTitle(frame.controls.querySelector('.node-title'), node.label, box.width - 28);
        else if (this.connections) fitTitle(frame.controls.querySelector('.node-title'), node.label, box.width - 28);
        if (node.node_kind === 'perspective') {
          const version = svgEl('text', { x: box.x + 14, y: box.y + 84, class: 'map-version' });
          version.textContent = `${node.version} · ${scene.expanded.includes(node.id) ? 'Collapse kinds to focus the view' : 'Expand to explore topic types'}`;
          controls.append(version);
        }
      }
    }
    this.paths = paths;
    this.labels = labels;
    this.drawEdges();
    this.updateSelection();
    if (nodes.length && !this.viewBox) this.fit();
    else if (this.viewBox) this.apply();
    restoreFocus(this.svg, previousFocus);
  }

  drawEdges() {
    const scene = this.drawingScene;
    const boxes = this.layout.boxes;
    this.edges = this.connections && !this.layout.guided
      ? revealedEdges(this.layout, this.scene.revealedPaths) : this.layout.edges || [];
    this.paths.replaceChildren();
    this.labels.replaceChildren();
    this.edgeControls = [];
    const labelBoxes = [];
    const obstacles = this.layout.nodes.filter(node => node.node_kind === 'facet').map(node => boxes.get(node.id));
    for (const edge of this.edges) {
      const source = boxes.get(edge.source), target = boxes.get(edge.target);
      if (!source || !target) continue;
      const summary = edge.category === 'summary' ? summaryLabel(scene, edge) : null;
      const predicate = edge.label || edge.predicate.split(':').at(-1);
      const text = this.layout.guided ? predicate : truncate(predicate, 18);
      const route = this.layout.routes.get(edge.id);
      const geometry = forceGeometry(source, target, route);
      if (geometry.bounds) labelBoxes.push(geometry.bounds);
      const group = svgEl('g', { role: 'button', tabindex: 0,
        'aria-label': `${edge.category}: ${subjectLabel(scene, edge.source, edge.target)} ${scene.predicateLabels?.[edge.predicate] || edge.predicate} ${subjectLabel(scene, edge.target, edge.source)}${summary ? ` · ${summary}` : ''}`,
        'data-map-edge': edge.category, 'data-map-edge-id': edge.id });
      const path = svgEl('path', { d: geometry.path,
        class: `edge-path highlighted ${edge.category === 'summary' ? 'derived' : ''}`,
        'marker-end': `url(#${this.svg.id}-arrow)` });
      group.append(path, svgEl('path', { d: geometry.path, class: 'edge-hit' }));
      activate(group, () => this.actions.edge(edge)); this.paths.append(group);
      // Labels remain readable without intercepting clicks on cards or arrows.
      {
        const label = svgEl('g', { class: 'edge-label', visibility: 'hidden', 'pointer-events': 'none' });
        const detail = edge.predicate + (summary ? ` · ${summary}` : edge.claims.length > 1 ? ` · ${edge.claims.length}` : '');
        const caption = svgEl('text', { 'text-anchor': 'middle', y: 3 }); caption.textContent = text; label.append(caption);
        this.labels.append(label);
        const width = caption.getComputedTextLength() + 16;
        const x = geometry.labelAnchor === 'start' ? -8 : geometry.labelAnchor === 'end' ? 8 - width : -width / 2;
        const preferred = { x: geometry.x + x, y: geometry.y - 12, width, height: 22 };
        const placed = placeLabel(preferred, obstacles);
        const center = { x: placed.x + width / 2, y: placed.y + 12 };
        label.setAttribute('transform', `translate(${center.x} ${center.y})`);
        label.prepend(svgEl('rect', { x: -width / 2, y: -12, width, height: 22 }));
        let leader;
        if (placed.x !== preferred.x || placed.y !== preferred.y) {
          const anchor = { x: geometry.x - center.x, y: geometry.y + 8 - center.y };
          leader = svgEl('line', { x1: geometry.x, y1: geometry.y + 8,
            x2: center.x + Math.max(-width / 2, Math.min(width / 2, anchor.x)),
            y2: center.y + Math.max(-12, Math.min(10, anchor.y)),
            class: 'map-label-leader', visibility: 'hidden', 'pointer-events': 'none' });
          group.prepend(leader); // Card text paints above leaders; captions paint above cards.
        }
        obstacles.push(placed); labelBoxes.push(placed);
        const control = { id: edge.id, group, path, label, leader };
        for (const event of ['mouseenter', 'mouseleave', 'focus', 'blur']) group.addEventListener(event, () => updateEdgeLabel(control));
        const tip = svgEl('title');
        // Native tooltips preview a few claims; the inspector provides the full set.
        const preview = summary ? edge.claims.slice(0, 3).map(claim =>
          `${subjectLabel(scene, claim.source, claim.target)} → ${claim.predicate} → ${subjectLabel(scene, claim.target, claim.source)}`) : [];
        if (summary && edge.claims.length > preview.length) preview.push(`…and ${edge.claims.length - preview.length} more. Select the connection to inspect all claims.`);
        tip.textContent = [detail, ...preview].join('\n');
        group.append(tip);
        this.edgeControls.push(control);
      }
    }
    // Side-arc labels extend beyond their frames and must remain reachable by Fit.
    this.layout.bounds = boundsFor([...boxes.values(), ...labelBoxes]);
  }
}
