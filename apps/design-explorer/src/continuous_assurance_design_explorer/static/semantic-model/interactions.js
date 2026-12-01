import { createGraphInteractions } from "/graph-core/interactions.js";
import { round } from "./dom.js";
import { edgeGeometry } from "./graph_geometry.js";
import { constrainNode } from "./layout.js";
import { hideSearch } from "./search.js";
import { els, POINTER_DRAG_THRESHOLD, state } from "./state.js";
import {
  applyViewBox,
  graphPointFromEvent,
  panViewBox,
  zoomViewBox,
} from "./viewport.js";

export function installGraphInteractions({
  renderAll,
  renderInspector,
}) {
  const interactions = createGraphInteractions({
    svg: els.graphSvg,
    state,
    getBounds: () => state.graphBounds,
    canStartNodeDrag: primaryButton,
    canStartPan: primaryButton,
    canStartPanAtTarget: event => event.target === els.graphSvg
      || event.target.matches(".area-frame > rect, .facet-frame > rect"),
    deferMovementUntilDrag: true,
    dragThreshold: POINTER_DRAG_THRESHOLD,
    preventDefaultOnDrag: true,
    pointerMovement: (drag, event) => Math.hypot(
      event.clientX - drag.clientX,
      event.clientY - drag.clientY,
    ),
    onPanStart: hideSearch,
    onSelect: (selection) => {
      state.selected = selection;
      renderAll();
    },
    onNodeDragMoveStart: (nodeId, drag) => {
      state.selected = { type: "node", id: nodeId };
      renderInspector();
      for (const selectedNode of els.graphSvg.querySelectorAll(
        ".node.selected",
      )) {
        selectedNode.classList.remove("selected");
      }
      drag.element.classList.add("selected");
    },
    onNodeMove: updateDraggedNode,
    onNodeDragEnd: (_nodeId, result) => {
      if (result.moved) renderAll();
    },
    viewport: {
      applyViewBox,
      graphPointFromEvent,
      panViewBox: (drag, event) => panViewBox(
        {
          origin: drag.box,
          startClient: { x: drag.clientX, y: drag.clientY },
        },
        event,
      ),
      zoomViewBox,
    },
  });
  interactions.install();

  function beginNodeDrag({ event, node, point, group }) {
    return interactions.beginNodeDrag(event, {
      id: node.id,
      point,
      captureTarget: group,
      element: group,
      incidentEdges: state.currentModel?.edges.filter(
        (edge) => (
          edge.source_id === node.id || edge.target_id === node.id
        ),
      ) || [],
    });
  }

  return { beginNodeDrag };
}

function primaryButton(event) {
  return event.button === 0;
}

function updateDraggedNode(nodeId, point, incidentEdges, drag) {
  point = constrainNode(state.currentModel, nodeId, point, state.positions, state.nodeSizes, state.regionSlots)
    || drag.origin;
  state.positions.set(nodeId, point);
  state.manualPositions.set(nodeId, point);
  drag.element.setAttribute(
    "transform",
    `translate(${round(point.x)} ${round(point.y)})`,
  );
  for (const edge of incidentEdges) updateEdge(edge);
}

function updateEdge(edge) {
  const geometry = edgeGeometry(
    edge,
    state.positions,
    state.parallel.get(edge.id),
    state.nodeSizes,
  );
  if (!geometry) return;
  state.routes.set(edge.id, geometry);
  for (const path of els.graphSvg.querySelectorAll("[data-edge-id]")) {
    if (path.getAttribute("data-edge-id") === edge.id) {
      path.setAttribute("d", geometry.d);
    }
  }
  for (const label of els.graphSvg.querySelectorAll(
    "[data-edge-label-id]",
  )) {
    if (label.getAttribute("data-edge-label-id") === edge.id) {
      label.setAttribute(
        "transform",
        `translate(${round(geometry.label.x)} ${round(geometry.label.y)})`,
      );
    }
  }
}
