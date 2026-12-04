import { setDocumentTitle } from '/assets/design-explorer/shell.js';
import { element as el, isUnmodifiedClick } from '../dom.mjs';
import { readScopedState, rememberOrigin } from '../state.mjs';
import { mapHref, mapViewForQuery, navigationTargetId, routeForLocation } from '../routing.mjs';
import { createMapSplitter } from './splitter.mjs';
import { MapCanvas } from './canvas.mjs';
import { facetReachability, toggleFacetPaths } from './reachability.mjs';
import { designSelection as selectDesign, designKinds, designKindsForSubject, readingStepForSubject } from './design-views.mjs';
import { renderDesignControls, renderDesignKinds, renderDesignActions } from './design-controls.mjs';
import { MAP_VIEWS } from './view-definitions.mjs';
import { READING_STEPS, readingStep, designStateKey } from './reading-steps.mjs';
import { comparePerspectives } from './layout.mjs';
import { action, renderInspector } from './inspector.mjs';
import { captureFocus, restoreFocus } from './focus.mjs';
import { MapPersistence } from './persistence.mjs';
import { createScene, ingest, reveal, selectNode, collapse, expand, expandToFacets, showPerspectives, discoveryLabel, ancestors, facetFor, perspectiveOf } from './model.mjs';
import { areaPalette } from '/assets/semantic-model/palette.js';
import { installPaneDividers } from '/assets/design-explorer/pane-dividers.js';

function emptyConnectionMessage(scene, selection) {
  if (!selection) return 'Select a topic to see its connections across Perspectives.';
  if (!selection.available) return 'No topics have been discovered for this view in the captured snapshot.';
  if (selection.selectedKindCount) return 'No topics match the selected classifications. Change a classification under its topic type in Graph controls.';
  if (readingStep(scene)) return 'No topics are shown for this step’s kind choices. Choose another step or enable a Topic type in Graph controls.';
  return 'Choose a topic type in Graph controls to show its topics.';
}

class SystemMapView {
  constructor(root, payload, services) {
    Object.assign(this, { root, payload, services });
    const saved = readScopedState('system-map', payload.snapshot_id);
    this.scene = createScene(saved);
    ingest(this.scene, payload);
    const params = new URLSearchParams(window.location.search);
    const initialView = params.has('focus_id') ? 'explore' : 'domain';
    const requested = mapViewForQuery(params) ?? saved?.designView ?? initialView;
    const unavailable = this.scene.viewAvailability[requested];
    if (this.transitionDesign(unavailable ? 'explore' : requested)) {
      const node = this.scene.selected?.type === 'node' && this.scene.nodes[this.scene.selected.id];
      this.scene.focus = node?.node_kind === 'facet-kind' ? node.owner : node?.id || null;
    }
    if (!Array.isArray(saved?.expanded)) expandToFacets(this.scene);
    this.order = [...payload.area_order];
    this.runs = new Map(); this.nextRun = 0;
    this.persistence = new MapPersistence(this.scene, payload.snapshot_id, message => {
      this.storageNotice = message; this.renderStatus();
    });
    this.build();
    window.addEventListener('pagehide', () => this.persistence.flush(), { once: true });
  }

  save() {
    this.rememberDesign();
    this.updateResetControl();
    this.persistence.schedule();
  }
  updateResetControl() {
    if (!this.resetControl || !this.designSelection || !this.connectionCanvas?.layout) return;
    const camera = this.scene.designViewBox;
    const moved = camera && !camera.fitted;
    const inspectionChanged = (this.scene.selected?.id ?? null) !== this.defaultPurpose();
    this.resetControl.disabled = !this.stepCustomized && !moved && !inspectionChanged;
  }

  async run(work, label = 'Graph request', token = null) {
    token ||= { id: ++this.nextRun };
    this.runs.set(token, { work, label, pending: true }); this.renderStatus();
    try { await work(); this.runs.delete(token); }
    catch (error) {
      if (this.services.handleApiError(error)) this.runs.delete(token);
      else this.runs.set(token, { work, label, pending: false, error });
    } finally { this.renderStatus(); }
  }

  renderStatus() {
    const focused = captureFocus(this.status);
    const pending = [...this.runs.values()].filter(run => run.pending).length;
    this.root.setAttribute('aria-busy', String(pending > 0));
    this.status.replaceChildren();
    if (pending) this.status.append(el('span', { text: `Loading captured graph… (${pending})` }));
    for (const [token, run] of this.runs) if (run.error) {
      this.status.append(el('div', { dataset: { focusScope: `request:${token.id}` } }, el('span', { text: `${run.label}: ${run.error.message || 'The map request failed.'}` }),
        action('Retry', () => this.run(run.work, run.label, token))));
    }
    const incomplete = Object.values(this.scene.discovery).filter(scope => !scope.inventory_complete || !scope.relationships_complete || !scope.definitions_complete);
    if (incomplete.length) this.status.append(el('span', { text: 'Discovery is incomplete for this captured snapshot. Counts may be lower bounds and some relationships or definitions are unavailable.' }));
    if (this.storageNotice) this.status.append(el('div', {}, el('span', { text: this.storageNotice }),
      action('Retry saving', () => this.persistence.flush())));
    restoreFocus(this.status, focused);
  }

  select(id, { inspectOnly = false, revealSubject = false, viewport } = {}) {
    const node = this.scene.nodes[id];
    const guided = this.scene.designView !== 'explore';
    inspectOnly ||= guided;
    const overview = (!guided && revealSubject && this.revealSubject(id)) || Boolean(this.overviewDirty);
    const toggling = viewport === 'connections' && !guided && node?.node_kind === 'facet';
    if (toggling && this.reached) {
      this.scene.revealedPaths = toggleFacetPaths(this.scene.revealedPaths, this.scene.connectionRoot, id, this.reached.predecessors);
      this.connectionCanvas.drawEdges();
    }
    const newRoot = !inspectOnly && node?.node_kind === 'facet' && this.scene.connectionRoot !== id;
    if (!inspectOnly) {
      if (node?.node_kind === 'facet') {
        if (newRoot) {
          this.scene.connectionViewBox = null;
          this.scene.revealedPaths = [];
        }
        this.scene.connectionRoot = id;
      } else if (node?.node_kind !== 'aspect') {
        this.scene.connectionRoot = null;
        this.scene.revealedPaths = [];
      }
    }
    selectNode(this.scene, id, { viewport });
    this.updateLocation(id);
    this.draw({ overview, connections: !inspectOnly, revealDirect: newRoot, designSelection: this.designSelection });
  }

  updateLocation(id) {
    const node = this.scene.nodes[id];
    this.scene.focus = (node?.node_kind === 'facet-kind' ? node.owner : id) || null;
    window.history.replaceState(null, '', mapHref(this.payload.snapshot_id, this.scene.focus, this.scene.designView));
  }

  show(id, { fromLink = false, inspectOnly = false } = {}) {
    const requestedView = this.scene.designView, needsLookup = !this.scene.nodes[id];
    const prepareView = () => {
      if (this.scene.designView === 'explore' || this.scene.designView !== requestedView) return;
      const kinds = designKindsForSubject(this.scene, id);
      if (kinds) {
        if ([...kinds].some(kind => !designKinds(this.scene).has(kind))) this.setDesignKinds([...kinds]);
      } else if ((fromLink || needsLookup) && !this.designSelection.nodes.has(id)) {
        const step = readingStepForSubject(this.scene, id);
        if (step) this.setReadingStep(step.id);
        else this.setDesign('explore');
      }
    };
    if (!this.scene.nodes[id]) {
      return this.run(async () => {
        const params = new URLSearchParams({ snapshot_id: this.payload.snapshot_id, operation: 'focus', focus_id: id });
        const payload = await this.services.fetchPage(`/api/design-explorer/continuous-assurance/system-map?${params}`);
        if (payload.kind !== 'continuous-assurance-map' || payload.snapshot_id !== this.payload.snapshot_id || payload.focus_id !== id) {
          throw new Error('The map response did not match the requested subject.');
        }
        ingest(this.scene, payload);
        this.overviewDirty = true; // Lookup can add a subject beneath already-expanded owners.
        if (!this.scene.nodes[id]) throw new Error(`The requested subject could not be found in this captured snapshot: ${id}`);
        prepareView();
        // A reader may have opened a design while this lookup was in flight.
        if (this.scene.designView !== 'explore') this.draw();
        this.select(id, { revealSubject: true, inspectOnly }); this.center(id);
      }, `Open map subject ${id}`);
    }
    prepareView();
    this.select(id, { revealSubject: true, inspectOnly }); this.center(id);
  }
  revealSubject(id) {
    const changed = this.scene.hiddenPerspectives.includes(perspectiveOf(this.scene, id))
      || ancestors(this.scene, facetFor(this.scene, id)?.id || id, true).some(owner => !this.scene.expanded.includes(owner));
    return reveal(this.scene, id) && changed;
  }
  center(id) {
    if (!this.scene.nodes[id]) return;
    id = facetFor(this.scene, id)?.id || id;
    if (this.scene.designView !== 'explore') {
      // A container or a hidden capability has inspector details but no guided box.
      this.connectionCanvas.focus(id);
      return;
    }
    if (this.revealSubject(id)) this.draw();
    if (this.scene.mapMode === 'focus' && this.connectionCanvas.layout.boxes.has(id)) this.connectionCanvas.focus(id);
    else { this.setMode('split'); this.canvas.focus(id); }
  }
  toggle(id) {
    if (this.scene.expanded.includes(id)) collapse(this.scene, id);
    else expand(this.scene, id);
    this.draw({ connections: false });
  }

  clearSelection(canvas) {
    if (!this.scene.selected && !this.scene.connectionRoot) return;
    this.scene.selected = null;
    if (this.scene.designView === 'explore') {
      this.scene.connectionRoot = null;
      this.scene.revealedPaths = [];
    }
    this.updateLocation();
    this.draw({ overview: false, connections: this.scene.designView === 'explore' });
    (canvas || (this.scene.mapMode === 'focus' ? this.connectionSvg : this.svg)).focus({ preventScroll: true });
  }

  rememberDesign() {
    const scene = this.scene;
    const selected = scene.selected?.type === 'node' ? { ...scene.selected } : null;
    if (scene.designView !== 'explore') scene.designStates[designStateKey(scene)] = {
      viewBox: scene.designViewBox, options: { ...scene.designOptions },
      selected,
    };
    else scene.explorationSelection = selected;
  }

  restoreInspection(selected) {
    // Inspection can name a container or a capability outside the visible kinds.
    this.scene.selected = selected?.type === 'node' && this.scene.nodes[selected.id] ? { ...selected } : null;
  }

  restoreDesign(mode) {
    const scene = this.scene, saved = scene.designStates[designStateKey(scene, mode)];
    scene.designViewBox = saved?.viewBox || null;
    scene.designOptions = { ...saved?.options };
    this.restoreInspection(saved?.selected);
  }

  transitionDesign(mode) {
    const scene = this.scene;
    if (mode === scene.designView || !Object.hasOwn(MAP_VIEWS, mode)) return false;
    if (scene.viewAvailability[mode]) return false;
    this.rememberDesign();
    if (scene.designView === 'explore') scene.explorationMode = scene.mapMode;
    scene.designView = mode;
    if (mode === 'explore') {
      this.designSelection = null;
      scene.mapMode = scene.explorationMode || 'split';
      this.restoreInspection(scene.explorationSelection);
    } else {
      this.restoreDesign(mode);
      scene.mapMode = 'focus';
      this.designSelection = selectDesign(scene);
    }
    return true;
  }

  setDesign(mode) {
    if (!this.transitionDesign(mode)) return;
    const scene = this.scene;
    this.selectDomainPurpose();
    this.updateLocation(scene.selected?.type === 'node' ? scene.selected.id : null);
    this.draw({ designSelection: this.designSelection });
  }

  selectDomainPurpose(reset = false) {
    const scene = this.scene;
    if (scene.designView !== 'domain' || readingStep(scene).id !== 'purpose' || scene.selected) return;
    if (!reset && Object.hasOwn(scene.designStates, designStateKey(scene))) return;
    const purpose = this.defaultPurpose();
    if (purpose) selectNode(scene, purpose);
  }

  defaultPurpose() {
    if (this.scene.designView !== 'domain' || readingStep(this.scene).id !== 'purpose') return null;
    const selection = this.designSelection || selectDesign(this.scene);
    const purposes = [...selection.facets].filter(id => this.scene.nodes[id].facet_kind === 'domain:purpose-and-scope');
    return purposes.length === 1 ? purposes[0] : null;
  }

  setReadingStep(id) {
    const scene = this.scene;
    const steps = READING_STEPS[scene.designView];
    if (!steps || id === readingStep(scene).id || !steps.some(step => step.id === id)) return;
    this.rememberDesign();
    scene.readingSteps[scene.designView] = id;
    this.restoreDesign(scene.designView);
    this.designSelection = selectDesign(scene);
    this.selectDomainPurpose();
    this.updateLocation(scene.selected?.type === 'node' ? scene.selected.id : null);
    this.draw({ overview: false, designSelection: this.designSelection });

  }

  setDesignKinds(kinds) {
    this.scene.designOptions.facetKinds = kinds;
    this.applyKindFilters();
  }

  setClassification(fieldId, selected) {
    const values = { ...this.scene.designOptions.classificationValues };
    if (selected === null) delete values[fieldId];
    else values[fieldId] = selected;
    this.scene.designOptions.classificationValues = values;
    this.applyKindFilters();
  }

  applyKindFilters() {
    this.scene.designViewBox = null;
    const selection = selectDesign(this.scene), selected = this.scene.selected;
    if ((selected?.type === 'node' && !selection?.nodes.has(selected.id)) || selected?.type === 'edge') {
      this.scene.selected = null; this.updateLocation();
    }
    this.draw({ overview: false, designSelection: selection });
  }

  resetDesign() {
    this.scene.designOptions = {};
    this.scene.designViewBox = null;
    this.scene.selected = null;
    this.designSelection = selectDesign(this.scene);
    this.selectDomainPurpose(true);
    this.updateLocation(this.scene.selected?.id);
    this.draw({ overview: false, designSelection: this.designSelection });
  }

  build() {
    setDocumentTitle('Design graph');
    this.root.classList.add('ca-system-map');
    this.root.dataset.view = 'system-map'; this.root.dataset.snapshotId = this.payload.snapshot_id;
    this.left = el('aside', { id: 'mapControls', className: 'map-left', dataset: { focusScope: 'left' }, attrs: { 'aria-label': 'Graph controls' } });
    this.inspector = el('aside', { id: 'mapInspector', className: 'map-inspector', attrs: { 'aria-label': 'Graph inspector' } });
    this.svg = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
    this.svg.setAttribute('aria-label', 'Design graph canvas. Arrow keys pan; plus and minus zoom; F fits the graph.');
    this.svg.setAttribute('tabindex', '0'); this.svg.setAttribute('role', 'group');
    this.svg.id = 'systemMapCanvas';
    this.designControls = el('section', { className: 'map-design-tools', dataset: { focusScope: 'design' }, attrs: { 'aria-label': 'Guided exploration' } });
    this.status = el('div', { className: 'map-status', attrs: { role: 'status', 'aria-live': 'polite' } });
    this.connectionSvg = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
    this.connectionSvg.id = 'selectedConnectionsCanvas';
    this.connectionSvg.setAttribute('aria-label', 'Selected connections canvas. Arrow keys pan; plus and minus zoom; F fits the connections.');
    this.connectionSvg.setAttribute('tabindex', '0'); this.connectionSvg.setAttribute('role', 'group');
    this.readableControl = action('Readable size', () => this.connectionCanvas.readable(this.scene.selected?.id));
    this.connectionHeading = el('h2', { className: 'map-connection-heading', hidden: true });
    this.connectionEmpty = el('p', { className: 'map-connection-empty', text: 'Select a topic to see its connections across Perspectives.' });
    const pane = (title, svg, name, canvas, empty = null) => {
      const zoomOut = action('−', () => canvas().zoom(1.25), { attrs: { 'aria-label': `Zoom out ${title}` } });
      const zoomIn = action('+', () => canvas().zoom(.8), { attrs: { 'aria-label': `Zoom in ${title}` } });
      if (name === 'connections') this.connectionZoom = { zoomOut, zoomIn };
      return el('section', {
        className: `map-pane map-${name}-pane`, dataset: { focusScope: name }, attrs: { 'aria-label': title },
      }, name === 'connections' ? this.connectionHeading : null, el('div', { className: 'map-canvas' }, svg, empty,
        el('div', { className: 'map-zoom-controls', attrs: { role: 'group', 'aria-label': 'Canvas zoom' } },
          action('Fit', () => canvas().fit()), zoomOut, zoomIn, name === 'connections' ? this.readableControl : null)));
    };
    const sideToggle = (label, state, pane, side) => {
      const control = action(label, () => {
        this.scene[state] = !this.scene[state];
        this.applyMode();
        if (pane === this.inspector && this.scene.inspectorOpen) {
          renderInspector(this);
          renderDesignActions(this);
        }
        this.save();
      }, { attrs: { 'aria-controls': pane.id } });
      control.classList.add('map-pane-toggle', `map-toggle-${side}`);
      return control;
    };
    this.controlsControl = sideToggle('Graph controls', 'controlsOpen', this.left, 'left');
    this.inspectorControl = sideToggle('Inspector', 'inspectorOpen', this.inspector, 'right');
    this.splitter = createMapSplitter(() => this.scene.splitRatio, ratio => this.setSplitRatio(ratio));
    this.help = el('footer', { className: 'map-help' });
    const center = el('section', { className: 'map-center', attrs: { 'aria-label': 'Graph exploration' } },
      this.controlsControl, this.inspectorControl, this.designControls, this.status,
      el('div', { className: 'map-viewports' },
        pane('Design graph', this.svg, 'overview', () => this.canvas), this.splitter,
        pane('Selected connections', this.connectionSvg, 'connections', () => this.connectionCanvas, this.connectionEmpty)),
      this.help);
    this.root.replaceChildren(this.left, center, this.inspector);
    installPaneDividers(this.root, 420, {
      left: { pane: this.left, min: 160, max: 360 },
      right: { pane: this.inspector, min: 220, max: 520 },
    });
    center.addEventListener('keydown', event => {
      const hasRoot = this.scene.designView === 'explore' && this.scene.connectionRoot;
      if (event.key === 'Escape' && (this.scene.selected || hasRoot)) {
        event.preventDefault();
        this.clearSelection(event.target.closest('svg'));
      }
    });
    this.inspector.addEventListener('click', event => {
      const link = event.target.closest('a[href]');
      if (!link || event.defaultPrevented || !isUnmodifiedClick(event)) return;
      const href = new URL(link.href);
      if (href.origin !== window.location.origin || !routeForLocation(href)?.kinds.includes('continuous-assurance-reading')) return;
      const targetId = navigationTargetId(href);
      if (!targetId) return;
      const originHref = window.location.pathname + window.location.search + window.location.hash;
      rememberOrigin({ targetId, originHref, originLabel: 'Design graph', predicate: 'navigation' });
      this.persistence.flush();
    });
    const clear = svg => this.clearSelection(svg);
    this.canvas = new MapCanvas(this.svg, this.scene, this.order, {
      clear, save: () => this.save(), flush: () => this.persistence.flush(), select: id => this.select(id), toggle: id => this.toggle(id),
    });
    this.connectionCanvas = new MapCanvas(this.connectionSvg, this.scene, this.order, {
      clear, save: () => this.save(), flush: () => this.persistence.flush(),
      select: id => this.select(id, { inspectOnly: true, viewport: this.scene.designView === 'explore' ? 'connections' : undefined }),
      edge: edge => this.inspectEdge(edge),
    }, true);
    this.applyMode();
  }

  inspectEdge(edge) {
    this.scene.selected = { type: 'edge', id: edge.id, viewport: 'connections' };
    this.renderSelection();
  }

  setMode(mode) {
    if (this.scene.designView === 'explore') {
      if (mode === 'focus') this.scene.splitRatio = 0;
      else if (this.scene.splitRatio === 0) this.scene.splitRatio = 40;
    }
    this.scene.mapMode = mode; this.applyMode(); this.save();
    if (mode === 'split' && this.overviewDirty) this.drawOverview();
  }

  setSplitRatio(ratio) {
    this.scene.splitRatio = ratio;
    this.setMode(ratio === 0 ? 'focus' : 'split');
  }

  applyMode() {
    this.root.dataset.mapMode = this.scene.mapMode;
    this.root.dataset.designView = this.scene.designView;
    this.root.dataset.readingStep = readingStep(this.scene)?.id || '';
    this.readableControl.hidden = this.scene.designView === 'explore';
    this.help.textContent = this.scene.designView === 'explore'
      ? 'Use the divider to show either pane · Click bare canvas to clear · Drag to pan · Scroll to zoom'
      : 'Select a topic to explore its connections · Click bare canvas to clear · Drag to pan · Scroll to zoom';
    this.root.classList.toggle('map-controls-hidden', !this.scene.controlsOpen);
    this.root.classList.toggle('map-inspector-hidden', !this.scene.inspectorOpen);
    const ratio = this.scene.splitRatio;
    this.root.style.setProperty('--map-overview-width', `${ratio}fr`);
    this.root.style.setProperty('--map-connections-width', `${100 - ratio}fr`);
    this.splitter.setAttribute('aria-valuenow', ratio);
    this.splitter.setAttribute('aria-valuetext', `Overview ${ratio}%, selected connections ${100 - ratio}%`);
    this.svg.closest('.map-pane').inert = this.scene.mapMode === 'focus';
    this.connectionSvg.closest('.map-pane').inert = this.scene.designView === 'explore' && ratio === 100;
    for (const [control, open, name, side] of [
      [this.controlsControl, this.scene.controlsOpen, 'graph controls', 'left'],
      [this.inspectorControl, this.scene.inspectorOpen, 'inspector', 'right'],
    ]) {
      control.title = `${open ? 'Collapse' : 'Expand'} ${name}`;
      control.setAttribute('aria-label', control.title);
      control.setAttribute('aria-expanded', String(open));
      control.textContent = (side === 'left') === open ? '‹' : '›';
    }
  }

  draw({ overview = true, connections = true, revealDirect = false, designSelection } = {}) {
    const focused = captureFocus(this.root);
    const switchedView = this.root.dataset.designView !== this.scene.designView
      || this.root.dataset.readingStep !== (readingStep(this.scene)?.id || '');
    this.applyMode();
    if (overview) {
      if (this.scene.mapMode === 'split') this.drawOverview();
      else this.overviewDirty = true;
    } else this.canvas.updateSelection();
    if (connections) {
      const root = this.scene.connectionRoot;
      const guided = this.scene.designView !== 'explore';
      this.designSelection = guided ? designSelection ?? selectDesign(this.scene) : null;
      const reached = guided ? this.designSelection : facetReachability(this.scene, root, this.order);
      this.reached = guided ? null : reached;
      if (revealDirect && !guided && reached) this.scene.revealedPaths = toggleFacetPaths([], root, root, reached.predecessors);
      this.connectionCanvas.draw(reached);
      this.connectionEmpty.hidden = Boolean(reached?.facets.size);
      this.connectionEmpty.textContent = emptyConnectionMessage(this.scene, this.designSelection);
      const title = !guided && reached ? `Connections for ${this.scene.nodes[root].label}` : MAP_VIEWS[this.scene.designView].title;
      this.connectionHeading.textContent = title;
      this.connectionHeading.hidden = guided || !reached;
      const pane = this.root.querySelector('.map-connections-pane');
      pane.setAttribute('aria-label', title);
      this.connectionZoom.zoomOut.setAttribute('aria-label', `Zoom out ${title}`);
      this.connectionZoom.zoomIn.setAttribute('aria-label', `Zoom in ${title}`);
      this.connectionSvg.setAttribute('aria-label', `${title} canvas. Arrow keys pan; plus and minus zoom; F fits the view.`);
    } else this.connectionCanvas.updateSelection();
    renderDesignControls(this); this.renderLeft(); renderInspector(this); renderDesignActions(this); this.save();
    if (switchedView) this.connectionCanvas.resizeViewport();
    restoreFocus(this.root, focused);
  }

  renderSelection() { this.draw({ overview: false, connections: false }); }

  drawOverview() {
    this.canvas.draw();
    this.overviewDirty = false;
  }

  renderLeft() {
    const { scene, left } = this;
    left.replaceChildren(el('a', { href: '/continuous-assurance/', text: '← System overview' }),
      el('h1', { text: 'Design graph' }));
    const guided = scene.designView !== 'explore';
    if (guided) renderDesignKinds(this);
    const filters = el('fieldset', { className: 'map-design-kinds map-perspectives' },
      el('legend', { text: 'Perspectives' }));
    if (!guided) left.append(filters);
    const scopes = [...this.payload.availability].sort((a, b) => comparePerspectives(
      scene.nodes[a.perspective] || { id: a.perspective },
      scene.nodes[b.perspective] || { id: b.perspective }, this.order));
    if (guided && scopes.some(scope => !scope.available || !scene.nodes[scope.perspective])) {
      left.append(el('h2', { text: 'Unavailable in this snapshot' }));
    }
    for (const scope of scopes) {
      const node = scene.nodes[scope.perspective];
      if (!node || !scope.available) {
        left.append(el('details', { className: 'map-unavailable' },
          el('summary', { text: `${node?.label || scope.perspective} · Unavailable` }),
          scope.blocked_dependencies.length
            ? el('p', { text: `Blocked by unavailable dependencies: ${scope.blocked_dependencies.join(', ')}` }) : null,
          ...scope.diagnostics.map(d => el('p', { text: d.message })))); continue;
      }
      if (guided) continue;
      const checkbox = el('input', { type: 'checkbox', dataset: { mapFocus: `show:${node.id}` }, attrs: { 'aria-label': `Show ${node.label}` } });
      checkbox.checked = !scene.hiddenPerspectives.includes(node.id);
      checkbox.addEventListener('change', () => {
        if (checkbox.checked) {
          showPerspectives(scene, [node.id]);
        } else scene.hiddenPerspectives = [...scene.hiddenPerspectives, node.id];
        this.draw();
      });
      const index = Math.max(0, this.order.indexOf(node.area_id));
      const count = scene.facetsByPerspective[node.id]?.length || 0;
      const row = el('label', {}, checkbox, el('span', { text: node.label }),
        el('small', { text: `${scene.discovery[node.id]?.inventory_complete ? '' : '≥'}${count}` }));
      row.style.setProperty('--area-stroke', areaPalette(index, node.area_id).stroke);
      row.title = discoveryLabel(scene, node);
      filters.append(row);
    }
    if (!this.payload.availability.length) left.append(el('p', { text: 'No Perspective availability was supplied for this snapshot.' }));
  }

  start() {
    const params = new URLSearchParams(window.location.search);
    const focus = params.get('focus_id'), sameFocus = focus === this.scene.focus;
    if (!focus) {
      this.selectDomainPurpose();
      if (this.scene.selected?.type === 'node') this.updateLocation(this.scene.selected.id);
    }
    this.draw({ designSelection: this.designSelection }); this.renderStatus();
    if (params.has('scope') || ((params.has('design') || mapViewForQuery(params)) && this.scene.designView === 'explore')) this.updateLocation(focus);
    const selected = this.scene.selected;
    const node = selected?.type === 'node' ? this.scene.nodes[selected.id] : null;
    const selectedFocus = node?.node_kind === 'facet-kind' ? node.owner : node?.id;
    const selectionExists = selectedFocus === focus
      || selected?.type === 'edge' && this.connectionCanvas.edges.some(edge => edge.id === selected.id);
    const restoringSelection = sameFocus && this.scene.nodes[focus] && selectionExists;
    if (focus && !restoringSelection) return this.show(focus, { fromLink: true });
  }
}

export function renderSystemMap(root, payload, services) {
  const view = new SystemMapView(root, payload, services); view.start(); return view;
}
