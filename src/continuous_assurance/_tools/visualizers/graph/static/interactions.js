import {
  applyViewBox,
  frameAtPoint,
  graphPointFromEvent,
  panViewBox,
  zoomViewBox,
} from "./viewport.js";

export function createGraphInteractions(options) {
  const { svg, state } = options;
  const viewport = {
    applyViewBox: options.viewport?.applyViewBox
      || (() => applyViewBox(svg, state.viewBox)),
    graphPointFromEvent: options.viewport?.graphPointFromEvent
      || ((event) => graphPointFromEvent(svg, state.viewBox, event)),
    panViewBox: options.viewport?.panViewBox
      || ((drag, event) => panViewBox(svg, drag, event)),
    zoomViewBox: options.viewport?.zoomViewBox
      || ((event) => zoomViewBox(
        state.viewBox,
        event,
        svg,
        options.getBounds(),
        options.zoom,
      )),
  };

  function install() {
    svg.addEventListener("click", handleCanvasClick);
    svg.addEventListener("wheel", handleWheel, { passive: false });
    svg.addEventListener("pointerdown", handlePointerDown);
    svg.addEventListener("pointermove", handlePointerMove);
    svg.addEventListener("pointerup", endPointerInteraction);
    svg.addEventListener("pointercancel", endPointerInteraction);
    svg.addEventListener("pointerleave", endPointerInteraction);
  }

  function beginNodeDrag(event, node) {
    if (
      state.dragging
      || options.canStartNodeDrag?.(event, node) === false
    ) {
      return false;
    }
    event.stopPropagation();
    const graphPoint = viewport.graphPointFromEvent(event);
    const captureTarget = node.captureTarget || svg;
    state.dragging = {
      type: "node",
      nodeId: node.id,
      pointerId: event.pointerId,
      captureTarget,
      clientX: event.clientX,
      clientY: event.clientY,
      start: graphPoint,
      origin: { ...node.point },
      incidentEdges: node.incidentEdges || [],
      element: node.element,
      moved: false,
    };
    if (!options.deferMovementUntilDrag) {
      svg.classList.add("dragging-node");
    }
    captureTarget.setPointerCapture(event.pointerId);
    options.onNodeDragStart?.(node.id, state.dragging, event);
    return true;
  }

  function handleCanvasClick(event) {
    if (state.suppressNextClick) {
      state.suppressNextClick = false;
      return;
    }
    const canHandleClick = options.canHandleCanvasClick?.(event)
      ?? event.target === svg;
    if (!canHandleClick) return;
    const point = viewport.graphPointFromEvent(event);
    if (options.selectionAtPoint) {
      options.onSelect?.(options.selectionAtPoint(point, event));
      return;
    }
    const frame = frameAtPoint(options.getFrames?.() || [], point);
    options.onSelect?.(
      frame ? options.selectionForFrame?.(frame) ?? null : null,
    );
  }

  function handleWheel(event) {
    if (options.canZoom?.(event) === false) return;
    event.preventDefault();
    if (!state.viewBox) return;
    state.viewBox = viewport.zoomViewBox(event);
    state.isFit = false;
    viewport.applyViewBox();
    options.onViewportChange?.();
  }

  function handlePointerDown(event) {
    const canStartAtTarget = options.canStartPanAtTarget?.(event)
      ?? event.target === svg;
    if (
      state.dragging
      || !canStartAtTarget
      || !state.viewBox
      || options.canStartPan?.(event) === false
    ) {
      return;
    }
    state.dragging = {
      type: "pan",
      clientX: event.clientX,
      clientY: event.clientY,
      pointerId: event.pointerId,
      captureTarget: svg,
      box: { ...state.viewBox },
      moved: false,
    };
    if (!options.deferMovementUntilDrag) svg.classList.add("panning");
    svg.setPointerCapture(event.pointerId);
    options.onPanStart?.(state.dragging, event);
  }

  function handlePointerMove(event) {
    const drag = state.dragging;
    if (
      !drag
      || drag.pointerId !== event.pointerId
      || !state.viewBox
    ) {
      return;
    }
    const crossedThreshold = (
      options.pointerMovement?.(drag, event)
      ?? pointerMovement(drag, event, viewport)
    )
      > (options.dragThreshold ?? 2);
    if (!drag.moved && crossedThreshold) {
      drag.moved = true;
      state.suppressNextClick = true;
      svg.classList.add(
        drag.type === "node" ? "dragging-node" : "panning",
      );
      if (drag.type === "node") {
        options.onNodeDragMoveStart?.(drag.nodeId, drag, event);
      }
    }
    if (options.deferMovementUntilDrag && !drag.moved) return;
    if (options.preventDefaultOnDrag) event.preventDefault();

    if (drag.type === "node") {
      moveNode(event);
      return;
    }
    state.viewBox = viewport.panViewBox(drag, event);
    state.isFit = false;
    viewport.applyViewBox();
    options.onViewportChange?.();
  }

  function moveNode(event) {
    const drag = state.dragging;
    const current = viewport.graphPointFromEvent(event);
    const deltaX = current.x - drag.start.x;
    const deltaY = current.y - drag.start.y;
    const point = {
      x: drag.origin.x + deltaX,
      y: drag.origin.y + deltaY,
    };
    state.positions.set(drag.nodeId, point);
    state.manualPositions.set(drag.nodeId, point);
    state.isFit = false;
    options.onNodeMove?.(
      drag.nodeId,
      point,
      drag.incidentEdges,
      drag,
    );
  }

  function endPointerInteraction(event) {
    if (
      !state.dragging
      || state.dragging.pointerId !== event.pointerId
    ) {
      return;
    }
    const drag = state.dragging;
    const canceled = event.type === "pointercancel";
    state.dragging = null;
    svg.classList.remove("panning", "dragging-node");
    try {
      if (
        !drag.captureTarget.hasPointerCapture
        || drag.captureTarget.hasPointerCapture(event.pointerId)
      ) {
        drag.captureTarget.releasePointerCapture(event.pointerId);
      }
    } catch {
      // Pointer capture may already have been released by the browser.
    }
    if (drag.type === "node") {
      options.onNodeDragEnd?.(drag.nodeId, {
        canceled,
        moved: drag.moved,
      });
    }
    if (canceled) {
      state.suppressNextClick = false;
    } else if (drag.moved) {
      window.setTimeout(() => {
        state.suppressNextClick = false;
      }, 0);
    }
  }

  return {
    install,
    beginNodeDrag,
    applyViewBox: viewport.applyViewBox,
    graphPointFromEvent: viewport.graphPointFromEvent,
  };
}

function pointerMovement(drag, event, viewport) {
  if (drag.type === "node") {
    const point = viewport.graphPointFromEvent(event);
    return Math.max(
      Math.abs(point.x - drag.start.x),
      Math.abs(point.y - drag.start.y),
    );
  }
  return Math.max(
    Math.abs(event.clientX - drag.clientX),
    Math.abs(event.clientY - drag.clientY),
  );
}
