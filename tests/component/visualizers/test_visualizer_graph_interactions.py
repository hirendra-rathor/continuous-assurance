"""Exercise search and pointer event handlers in Node through a simulated DOM."""

from __future__ import annotations

import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest


REPO_ROOT = Path(__file__).resolve().parents[3]
GRAPH_STATIC = REPO_ROOT / "src" / "continuous_assurance" / "_tools" / "visualizers" / "graph" / "static"
VISUALIZER_CORE_STATIC = (
    REPO_ROOT / "src" / "continuous_assurance" / "_tools" / "visualizers" / "core" / "static"
)


class SharedGraphInteractionTests(unittest.TestCase):
    def test_search_results_use_a_listbox_with_roving_keyboard_focus(
        self,
    ) -> None:
        node = shutil.which("node")
        if node is None:
            self.skipTest("Node.js is required for search interaction tests")

        with tempfile.TemporaryDirectory() as temporary_directory:
            temporary = Path(temporary_directory)
            search_module = temporary / "search.mjs"
            search_module.write_text(
                (VISUALIZER_CORE_STATIC / "search.js").read_text(
                    encoding="utf-8",
                ),
                encoding="utf-8",
            )
            script = _SEARCH_REGRESSION_SCRIPT.replace(
                "__SEARCH_URI__",
                json.dumps(search_module.as_uri()),
            )
            result = subprocess.run(
                [node, "--input-type=module", "--eval", script],
                cwd=REPO_ROOT,
                capture_output=True,
                text=True,
                timeout=15,
                check=False,
            )

        self.assertEqual(result.returncode, 0, result.stderr or result.stdout)

    def test_pointer_events_are_owned_by_one_active_pointer(self) -> None:
        node = shutil.which("node")
        if node is None:
            self.skipTest("Node.js is required for graph interaction tests")

        with tempfile.TemporaryDirectory() as temporary_directory:
            temporary = Path(temporary_directory)
            (temporary / "viewport.mjs").write_text(
                (GRAPH_STATIC / "viewport.js").read_text(encoding="utf-8"),
                encoding="utf-8",
            )
            (temporary / "interactions.mjs").write_text(
                (GRAPH_STATIC / "interactions.js")
                .read_text(encoding="utf-8")
                .replace('"./viewport.js"', '"./viewport.mjs"'),
                encoding="utf-8",
            )
            script = _NODE_REGRESSION_SCRIPT.replace(
                "__INTERACTIONS_URI__",
                json.dumps((temporary / "interactions.mjs").as_uri()),
            )
            result = subprocess.run(
                [node, "--input-type=module", "--eval", script],
                cwd=REPO_ROOT,
                capture_output=True,
                text=True,
                timeout=15,
                check=False,
            )

        self.assertEqual(result.returncode, 0, result.stderr or result.stdout)


_SEARCH_REGRESSION_SCRIPT = r"""
import assert from "node:assert/strict";
import {
  hideSearchResults,
  renderSearchResults,
} from __SEARCH_URI__;

class FakeClassList {
  constructor() {
    this.names = new Set();
  }

  add(...names) {
    for (const name of names) this.names.add(name);
  }

  contains(name) {
    return this.names.has(name);
  }

  toggle(name, force) {
    const active = force === undefined ? !this.names.has(name) : force;
    if (active) this.names.add(name);
    else this.names.delete(name);
    return active;
  }
}

class FakeElement {
  constructor(tagName) {
    this.tagName = tagName;
    this.attributes = new Map();
    this.children = [];
    this.classList = new FakeClassList();
    this.className = "";
    this.dataset = {};
    this.listeners = new Map();
    this.tabIndex = -1;
    this.textContent = "";
  }

  addEventListener(type, callback) {
    if (!this.listeners.has(type)) this.listeners.set(type, []);
    this.listeners.get(type).push(callback);
  }

  append(...children) {
    this.children.push(...children);
  }

  dispatch(type, event = {}) {
    for (const callback of this.listeners.get(type) || []) {
      callback({ target: this, ...event });
    }
  }

  focus() {
    document.activeElement = this;
    this.dispatch("focus");
  }

  getAttribute(name) {
    return this.attributes.get(name) ?? null;
  }

  replaceChildren(...children) {
    this.children = [...children];
  }

  setAttribute(name, value) {
    this.attributes.set(name, String(value));
  }
}

globalThis.document = {
  activeElement: null,
  createElement: (tagName) => new FakeElement(tagName),
  createTextNode: (text) => ({ textContent: String(text) }),
};

const container = new FakeElement("div");
const selected = [];
const results = [
  { type: "node", id: "alpha", label: "Alpha", detail: "first" },
  { type: "node", id: "beta", label: "Beta", detail: "second" },
  { type: "edge", id: "gamma", label: "Gamma", detail: "third" },
];
renderSearchResults(container, results, {
  onSelect: (result) => selected.push(result.id),
});

assert.equal(container.getAttribute("role"), "listbox");
assert.equal(container.getAttribute("aria-label"), "Search results");
assert.equal(container.classList.contains("hidden"), false);
assert.equal(container.children.length, 3);
assert.deepEqual(
  container.children.map((row) => row.getAttribute("role")),
  ["option", "option", "option"],
);
assert.deepEqual(
  container.children.map((row) => row.tabIndex),
  [0, -1, -1],
);

function press(row, key) {
  let prevented = false;
  row.dispatch("keydown", {
    key,
    preventDefault() {
      prevented = true;
    },
  });
  return prevented;
}

container.children[0].focus();
assert.equal(press(container.children[0], "ArrowDown"), true);
assert.equal(document.activeElement, container.children[1]);
assert.deepEqual(
  container.children.map((row) => row.tabIndex),
  [-1, 0, -1],
);
assert.equal(press(container.children[1], "ArrowUp"), true);
assert.equal(document.activeElement, container.children[0]);
assert.equal(press(container.children[0], "ArrowUp"), true);
assert.equal(document.activeElement, container.children[2]);
assert.equal(press(container.children[2], "Enter"), true);
assert.deepEqual(selected, ["gamma"]);

hideSearchResults(container);
assert.equal(container.children.length, 0);
assert.equal(container.classList.contains("hidden"), true);
"""


_NODE_REGRESSION_SCRIPT = r"""
import assert from "node:assert/strict";
import { createGraphInteractions } from __INTERACTIONS_URI__;

globalThis.window = {
  setTimeout(callback) {
    callback();
  },
};
const listeners = new Map();
const activeClasses = new Set();
const captures = [];
const releases = [];
const interactionSvg = {
  addEventListener(type, callback) {
    listeners.set(type, callback);
  },
  classList: {
    add(...names) {
      for (const name of names) activeClasses.add(name);
    },
    remove(...names) {
      for (const name of names) activeClasses.delete(name);
    },
  },
  getBoundingClientRect() {
    return { left: 0, top: 0, width: 1000, height: 700 };
  },
  setAttribute() {},
  setPointerCapture(pointerId) {
    captures.push(pointerId);
  },
  hasPointerCapture(pointerId) {
    return captures.includes(pointerId) && !releases.includes(pointerId);
  },
  releasePointerCapture(pointerId) {
    releases.push(pointerId);
  },
};
const state = {
  viewBox: { x: 0, y: 0, width: 1000, height: 700 },
  positions: new Map(),
  manualPositions: new Map(),
  dragging: null,
  suppressNextClick: false,
};
const ended = [];
const interactions = createGraphInteractions({
  svg: interactionSvg,
  state,
  getBounds: () => state.viewBox,
  onNodeDragEnd: (nodeId, result) => ended.push({ nodeId, ...result }),
});
interactions.install();
assert.ok(listeners.has("pointercancel"));

function pointerEvent(type, pointerId, overrides = {}) {
  return {
    type,
    pointerId,
    target: interactionSvg,
    clientX: 10,
    clientY: 10,
    preventDefault() {},
    stopPropagation() {},
    ...overrides,
  };
}

listeners.get("pointerdown")(pointerEvent("pointerdown", 7));
assert.equal(state.dragging.pointerId, 7);
listeners.get("pointerdown")(pointerEvent("pointerdown", 9));
assert.equal(state.dragging.pointerId, 7);
assert.deepEqual(captures, [7]);
const panOrigin = { ...state.viewBox };
listeners.get("pointermove")(
  pointerEvent("pointermove", 9, { clientX: 200, clientY: 200 }),
);
assert.deepEqual(state.viewBox, panOrigin);
listeners.get("pointerup")(pointerEvent("pointerup", 9));
listeners.get("pointercancel")(pointerEvent("pointercancel", 9));
assert.equal(state.dragging.pointerId, 7);
listeners.get("pointercancel")(pointerEvent("pointercancel", 7));
assert.equal(state.dragging, null);
assert.deepEqual(releases, [7]);
assert.equal(activeClasses.size, 0);

const nodeCapture = {
  captured: [],
  released: [],
  setPointerCapture(pointerId) {
    this.captured.push(pointerId);
  },
  hasPointerCapture(pointerId) {
    return this.captured.includes(pointerId)
      && !this.released.includes(pointerId);
  },
  releasePointerCapture(pointerId) {
    this.released.push(pointerId);
  },
};
assert.equal(
  interactions.beginNodeDrag(
    pointerEvent("pointerdown", 11),
    {
      id: "alpha",
      point: { x: 0, y: 0 },
      captureTarget: nodeCapture,
    },
  ),
  true,
);
assert.equal(
  interactions.beginNodeDrag(
    pointerEvent("pointerdown", 12),
    { id: "beta", point: { x: 0, y: 280 } },
  ),
  false,
);
listeners.get("pointermove")(
  pointerEvent("pointermove", 12, { clientX: 500, clientY: 500 }),
);
assert.equal(state.positions.has("alpha"), false);
listeners.get("pointercancel")(pointerEvent("pointercancel", 11));
assert.equal(state.dragging, null);
assert.deepEqual(nodeCapture.released, [11]);
assert.equal(ended.length, 1);
assert.equal(ended[0].nodeId, "alpha");
assert.equal(ended[0].canceled, true);
"""


if __name__ == "__main__":
    unittest.main()
