// Save only navigation preferences. Discovery is rebuilt from the captured API
// inventory on return, so corpus volume cannot overflow saved graph data.
import { scopedStateKey } from '../state.mjs';

const SAVE_DELAY = 200;

export function returnScene(scene) {
  const fields = ['expanded', 'selected', 'focus',
    'hiddenPerspectives', 'viewBox', 'childBrowsers',
    'designView', 'designOptions', 'designViewBox', 'designStates', 'readingSteps', 'explorationMode', 'explorationSelection',
    'connectionRoot', 'revealedPaths', 'connectionViewBox', 'mapMode', 'splitRatio', 'controlsOpen', 'inspectorOpen'];
  return Object.fromEntries(fields.map(key => [key, scene[key]]));
}

export class MapPersistence {
  constructor(scene, snapshot, report, storage) {
    Object.assign(this, { scene, report, key: scopedStateKey('system-map', snapshot) });
    try { this.storage = storage === undefined ? window.sessionStorage : storage; } catch { this.storage = null; }
    this.timer = null; this.lastSaved = null;
  }

  schedule() {
    clearTimeout(this.timer);
    this.timer = setTimeout(() => this.flush(), SAVE_DELAY);
  }

  flush() {
    clearTimeout(this.timer); this.timer = null;
    let failure;
    try {
      const text = JSON.stringify(returnScene(this.scene));
      if (!this.storage) failure = 'Browser storage is unavailable.';
      else {
        if (text !== this.lastSaved) this.storage.setItem(this.key, text);
        this.lastSaved = text; this.report(''); return true;
      }
    } catch { failure = 'The browser could not save the current map.'; }
    this.lastSaved = null;
    // Never let a failed update leave an older scene masquerading as the current one.
    try { this.storage?.removeItem(this.key); } catch { /* The visible warning also covers unavailable storage. */ }
    this.report(`${failure} Returning will reopen the selected subject without the current exploration. Continue exploring here or retry saving before leaving.`);
    return false;
  }
}
