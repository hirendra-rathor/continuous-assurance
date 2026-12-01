const STATE_PREFIX = "design-explorer.ca.";
const SNAPSHOT_KEY = `${STATE_PREFIX}snapshot`;
const ORIGIN_KEY = `${STATE_PREFIX}origin`;

function defaultStorage() {
  try {
    return window.sessionStorage;
  } catch {
    return null;
  }
}

function readText(key, storage = defaultStorage()) {
  if (!storage) return null;
  try {
    return storage.getItem(key);
  } catch {
    return null;
  }
}

function writeText(key, value, storage = defaultStorage()) {
  if (!storage) return;
  try {
    storage.setItem(key, value);
  } catch {
    // Presentation state must never block model reading.
  }
}

function remove(key, storage = defaultStorage()) {
  if (!storage) return;
  try {
    storage.removeItem(key);
  } catch {
    // Presentation state must never block model reading.
  }
}

function readJson(key, fallback = null, storage = defaultStorage()) {
  const value = readText(key, storage);
  if (!value) return fallback;
  try {
    return JSON.parse(value);
  } catch {
    remove(key, storage);
    return fallback;
  }
}

function writeJson(key, value, storage = defaultStorage()) {
  writeText(key, JSON.stringify(value), storage);
}

function clearPresentationState(storage = defaultStorage()) {
  if (!storage) return;
  try {
    const keys = [];
    for (let index = 0; index < storage.length; index += 1) {
      const key = storage.key(index);
      if (key?.startsWith(STATE_PREFIX)) keys.push(key);
    }
    for (const key of keys) storage.removeItem(key);
  } catch {
    // A failed cleanup cannot make the API snapshot unsafe.
  }
}

function adoptSnapshot(snapshotId, storage = defaultStorage()) {
  const previous = readText(SNAPSHOT_KEY, storage);
  const changed = Boolean(previous && previous !== snapshotId);
  if (changed) clearPresentationState(storage);
  writeText(SNAPSHOT_KEY, snapshotId, storage);
  return changed;
}

function scopedStateKey(kind, id) {
  return `${STATE_PREFIX}presentation.${kind}.${encodeURIComponent(id)}`;
}

function readScopedState(kind, id, fallback = {}, storage = defaultStorage()) {
  return readJson(scopedStateKey(kind, id), fallback, storage);
}

function writeScopedState(kind, id, value, storage = defaultStorage()) {
  writeJson(scopedStateKey(kind, id), value, storage);
}

function rememberOrigin(origin, storage = defaultStorage()) {
  writeJson(ORIGIN_KEY, origin, storage);
}

function readOrigin(targetId, storage = defaultStorage()) {
  const origin = readJson(ORIGIN_KEY, null, storage);
  return origin?.targetId === targetId ? origin : null;
}

function clearOrigin(storage = defaultStorage()) {
  remove(ORIGIN_KEY, storage);
}

export {
  ORIGIN_KEY,
  SNAPSHOT_KEY,
  STATE_PREFIX,
  adoptSnapshot,
  clearOrigin,
  clearPresentationState,
  readJson,
  readOrigin,
  readScopedState,
  rememberOrigin,
  scopedStateKey,
  writeJson,
  writeScopedState,
};
