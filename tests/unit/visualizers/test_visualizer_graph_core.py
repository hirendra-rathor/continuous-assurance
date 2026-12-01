"""Check graph geometry and viewport helpers in Node with fixed graph and display inputs."""

from __future__ import annotations

import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest


REPO_ROOT = Path(__file__).resolve().parents[3]
GRAPH_STATIC = REPO_ROOT / "src" / "continuous_assurance" / "_tools" / "visualizers" / "graph" / "static"
CORE_STATIC = REPO_ROOT / "src" / "continuous_assurance" / "_tools" / "visualizers" / "core" / "static"


class SharedGraphCoreTests(unittest.TestCase):
    def test_shared_geometry_and_viewport_contracts(self) -> None:
        node = shutil.which("node")
        if node is None:
            self.skipTest("Node.js is required for shared graph-core tests")

        with tempfile.TemporaryDirectory() as temporary_directory:
            temporary = Path(temporary_directory)
            geometry_source = (GRAPH_STATIC / "geometry.js").read_text(
                encoding="utf-8",
            )
            browser_import = 'from "/visualizer-core/strings.js";'
            self.assertEqual(geometry_source.count(browser_import), 1)
            (temporary / "geometry.mjs").write_text(
                geometry_source.replace(
                    browser_import,
                    'from "./strings.mjs";',
                ),
                encoding="utf-8",
            )
            (temporary / "strings.mjs").write_text(
                (CORE_STATIC / "strings.js").read_text(encoding="utf-8"),
                encoding="utf-8",
            )
            (temporary / "viewport.mjs").write_text(
                (GRAPH_STATIC / "viewport.js").read_text(encoding="utf-8"),
                encoding="utf-8",
            )
            (temporary / "region-grid.mjs").write_text(
                (GRAPH_STATIC / "layout" / "region-grid.js").read_text(
                    encoding="utf-8",
                ),
                encoding="utf-8",
            )
            script = _NODE_REGRESSION_SCRIPT.replace(
                "__GEOMETRY_URI__",
                json.dumps((temporary / "geometry.mjs").as_uri()),
            ).replace(
                "__VIEWPORT_URI__",
                json.dumps((temporary / "viewport.mjs").as_uri()),
            ).replace(
                "__LAYOUT_URI__",
                json.dumps((temporary / "region-grid.mjs").as_uri()),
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


_NODE_REGRESSION_SCRIPT = r"""
import assert from "node:assert/strict";
import {
  edgeGeometry,
  graphBounds,
  parallelOffsets,
  sampleRoute,
} from __GEOMETRY_URI__;
import {
  panViewBox,
  zoomViewBox,
} from __VIEWPORT_URI__;
import {
  computeRegionGridLayout,
  regionFrames,
} from __LAYOUT_URI__;

const positions = new Map([
  ["alpha", { x: 0, y: 0 }],
  ["beta", { x: 0, y: 280 }],
]);
const parallelEdges = [
  {
    id: "low",
    source: "alpha",
    target: "beta",
    relationship: "low-priority",
    rank: 1,
  },
  {
    id: "high",
    source: "alpha",
    target: "beta",
    relationship: "high-priority",
    rank: 3,
  },
  {
    id: "middle",
    source: "alpha",
    target: "beta",
    relationship: "middle-priority",
    rank: 2,
  },
];
const parallel = parallelOffsets(parallelEdges, {
  compareEdges: (left, right) => right.rank - left.rank,
});
const laneOrder = [...parallel.entries()]
  .sort((left, right) => left[1].index - right[1].index);
assert.deepEqual(
  laneOrder.map(([id]) => id),
  ["high", "middle", "low"],
);
assert.deepEqual(
  laneOrder.map(([, lane]) => ({
    index: lane.index,
    count: lane.count,
    lane: lane.lane,
    orientation: lane.orientation,
    labelT: lane.labelT,
  })),
  [
    { index: 0, count: 3, lane: -1, orientation: 1, labelT: 0.4 },
    { index: 1, count: 3, lane: 0, orientation: 1, labelT: 0.5 },
    { index: 2, count: 3, lane: 1, orientation: 1, labelT: 0.6 },
  ],
);

const parallelRoutes = parallelEdges.map((edge) =>
  edgeGeometry(edge, positions, parallel.get(edge.id)),
);
assert.equal(new Set(parallelRoutes.map((route) => route.d)).size, 3);
assert.equal(
  new Set(
    parallelRoutes.map((route) => `${route.label.x}:${route.label.y}`),
  ).size,
  3,
);
assert.deepEqual(
  parallelRoutes.map((route) => route.label.label).sort(),
  parallelEdges.map((edge) => edge.relationship).sort(),
);

const reciprocalEdges = [
  {
    id: "forward",
    source: "alpha",
    target: "beta",
    relationship: "contains",
  },
  {
    id: "reverse",
    source: "beta",
    target: "alpha",
    relationship: "belongs-to",
  },
];
const reciprocal = parallelOffsets(reciprocalEdges);
assert.equal(reciprocal.get("forward").orientation, 1);
assert.equal(reciprocal.get("reverse").orientation, -1);
const forwardRoute = edgeGeometry(
  reciprocalEdges[0],
  positions,
  reciprocal.get("forward"),
);
const reverseRoute = edgeGeometry(
  reciprocalEdges[1],
  positions,
  reciprocal.get("reverse"),
);
assert.notEqual(forwardRoute.d, reverseRoute.d);
assert.notDeepEqual(forwardRoute.label, reverseRoute.label);
assert.equal(forwardRoute.curve.kind, "quadratic");
const sampledForwardRoute = sampleRoute(forwardRoute, 4);
assert.equal(sampledForwardRoute.length, 5);
assert.deepEqual(
  sampleRoute({ ...forwardRoute, d: "future path encoding" }, 4),
  sampledForwardRoute,
);

const loops = [
  {
    id: "loop-a",
    source: "alpha",
    target: "alpha",
    relationship: "retries",
  },
  {
    id: "loop-b",
    source: "alpha",
    target: "alpha",
    relationship: "recovers",
  },
];
const loopOffsets = parallelOffsets(loops);
const loopRoutes = loops.map((edge) =>
  edgeGeometry(edge, positions, loopOffsets.get(edge.id)),
);
for (const route of loopRoutes) {
  assert.match(route.d, /^M .+ C .+/);
  assert.doesNotMatch(route.d, /NaN|Infinity/);
  assert.ok(Number.isFinite(route.label.x));
  assert.ok(Number.isFinite(route.label.y));
}
assert.notEqual(loopRoutes[0].d, loopRoutes[1].d);
assert.notDeepEqual(loopRoutes[0].label, loopRoutes[1].label);

const nodes = [{ id: "alpha" }, { id: "beta" }];
const boundsOptions = {
  minimumPadding: 10,
  minimumWidth: 1,
  minimumHeight: 1,
};
const plainBounds = graphBounds(
  nodes,
  positions,
  [],
  new Map(),
  boundsOptions,
);
assert.deepEqual(
  plainBounds,
  { x: -10, y: -10, width: 260, height: 396 },
);
const narrowLabelBounds = graphBounds(
  nodes,
  positions,
  [],
  new Map([["route", { distance: 0 }]]),
  { ...boundsOptions, labelMaxWidth: 20 },
);
assert.deepEqual(
  narrowLabelBounds,
  { x: -24, y: -24, width: 288, height: 424 },
);
const displacedBounds = graphBounds(
  nodes,
  positions,
  [],
  new Map([["route", { distance: 900 }]]),
  boundsOptions,
);
assert.ok(displacedBounds.x < plainBounds.x);
assert.ok(displacedBounds.y < plainBounds.y);
assert.ok(displacedBounds.width > plainBounds.width);
assert.ok(displacedBounds.height > plainBounds.height);

const nodeSizeForArguments = [];
const recordNodeSizeFor = (resolver) => (...receivedArguments) => {
  nodeSizeForArguments.push(receivedArguments);
  return resolver(receivedArguments[0]);
};
const variableSize = recordNodeSizeFor((id) => ({
  alpha: { width: 300, height: 200 },
  beta: { width: 100, height: 50 },
}[id]));
const mixedPositions = new Map([
  ["alpha", { x: 0, y: 0 }],
  ["beta", { x: 500, y: 75 }],
]);
const mixedRoute = edgeGeometry(
  { id: "mixed", source: "alpha", target: "beta", relationship: "uses" },
  mixedPositions,
  undefined,
  { nodeSizeFor: variableSize },
);
assert.deepEqual(mixedRoute.curve.points[0], { x: 300, y: 100 });
assert.deepEqual(mixedRoute.curve.points[2], { x: 500, y: 100 });
assert.deepEqual(
  graphBounds(
    nodes,
    mixedPositions,
    [],
    new Map(),
    {
      ...boundsOptions,
      nodeSizeFor: variableSize,
    },
  ),
  { x: -10, y: -10, width: 620, height: 220 },
);

const uniformModel = {
  nodes: [
    { id: "alpha", label: "Alpha" },
    { id: "beta", label: "Beta" },
    { id: "gamma", label: "Gamma" },
    { id: "delta", label: "Delta" },
    { id: "epsilon", label: "Epsilon" },
    { id: "zeta", label: "Zeta" },
  ],
  edges: [
    { id: "north-flow", source: "alpha", target: "gamma" },
    { id: "south-flow", source: "delta", target: "zeta" },
  ],
  activeRegions: [
    { id: "north", label: "North" },
    { id: "south", label: "South" },
  ],
  nodeRegions: new Map([
    ["alpha", "north"],
    ["beta", "north"],
    ["gamma", "north"],
    ["delta", "south"],
    ["epsilon", "south"],
    ["zeta", "south"],
  ]),
};
const uniformLayout = computeRegionGridLayout(uniformModel);
assert.deepEqual(
  [...uniformLayout.positions.entries()],
  [
    ["alpha", { x: 134, y: 152 }],
    ["beta", { x: 134, y: 332 }],
    ["gamma", { x: 448, y: 242 }],
    ["delta", { x: 946, y: 152 }],
    ["epsilon", { x: 946, y: 332 }],
    ["zeta", { x: 1260, y: 242 }],
  ],
);
assert.deepEqual(
  [...uniformLayout.regionSlots.entries()],
  [
    [
      "north",
      {
        id: "north",
        label: "North",
        x: 98,
        y: 98,
        width: 626,
        height: 438,
      },
    ],
    [
      "south",
      {
        id: "south",
        label: "South",
        x: 910,
        y: 98,
        width: 626,
        height: 438,
      },
    ],
  ],
);
assert.deepEqual(
  regionFrames(
    uniformModel,
    uniformLayout.positions,
    uniformLayout.regionSlots,
  ),
  [
    {
      id: "north",
      label: "North",
      x: 98,
      y: 108,
      width: 626,
      height: 364,
    },
    {
      id: "south",
      label: "South",
      x: 910,
      y: 108,
      width: 626,
      height: 364,
    },
  ],
);

const variableModel = {
  nodes: [
    { id: "alpha", label: "Alpha" },
    { id: "beta", label: "Beta" },
    { id: "gamma", label: "Gamma" },
  ],
  edges: [],
  activeRegions: [{ id: "region", label: "Region" }],
  nodeRegions: new Map([
    ["alpha", "region"],
    ["beta", "region"],
    ["gamma", "region"],
  ]),
};
const variableLayoutSize = recordNodeSizeFor((id) => (
  id === "beta" ? { width: 360, height: 240 } : undefined
));
const variableLayout = computeRegionGridLayout(
  variableModel,
  new Map(),
  {
    nodeSizeFor: variableLayoutSize,
  },
);
assert.equal(
  variableLayout.positions.get("beta").y
    - variableLayout.positions.get("alpha").y,
  180,
);
assert.equal(
  variableLayout.positions.get("gamma").y
    - variableLayout.positions.get("beta").y,
  324,
);
const variableFrames = regionFrames(
  variableModel,
  variableLayout.positions,
  variableLayout.regionSlots,
  {
    nodeSizeFor: variableLayoutSize,
  },
);
assert.equal(variableFrames.length, 1);
assert.equal(variableFrames[0].width, 432);
assert.equal(variableFrames[0].height, 688);
assert.ok(nodeSizeForArguments.length > 0);
for (const receivedArguments of nodeSizeForArguments) {
  assert.equal(receivedArguments.length, 1);
  assert.equal(typeof receivedArguments[0], "string");
}

const svg = {
  getBoundingClientRect() {
    return { left: 10, top: 20, width: 800, height: 400 };
  },
};
const viewBox = { x: -100, y: -50, width: 1000, height: 500 };
const bounds = { x: -50, y: -50, width: 100, height: 100 };
const zoomOptions = {
  sensitivity: 100,
  minimumWidth: 240,
  minimumMaximumWidth: 1600,
  maximumScale: 1,
};
const minimumZoom = zoomViewBox(
  viewBox,
  { clientX: 210, clientY: 220, deltaY: -Infinity },
  svg,
  bounds,
  zoomOptions,
);
const maximumZoom = zoomViewBox(
  viewBox,
  { clientX: 210, clientY: 220, deltaY: Infinity },
  svg,
  bounds,
  zoomOptions,
);
assert.equal(minimumZoom.width, 240);
assert.equal(maximumZoom.width, 1600);
assert.equal(minimumZoom.height, 120);
assert.equal(maximumZoom.height, 800);
assert.ok(Object.values(minimumZoom).every(Number.isFinite));
assert.ok(Object.values(maximumZoom).every(Number.isFinite));

const panned = panViewBox(
  svg,
  { clientX: 200, clientY: 100, box: viewBox },
  { clientX: 360, clientY: 180 },
);
assert.deepEqual(
  panned,
  { x: -300, y: -150, width: 1000, height: 500 },
);
assert.ok(Object.values(panned).every(Number.isFinite));
"""


if __name__ == "__main__":
    unittest.main()
