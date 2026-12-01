import { round } from "./dom.js";
import {
  applyViewBox as applyCoreViewBox,
  graphPointFromEvent as coreGraphPointFromEvent,
  panViewBox as corePanViewBox,
  zoomViewBox as coreZoomViewBox,
} from "/graph-core/viewport.js";
import { els, state } from "./state.js";

const DEFAULT_VIEW_BOX = Object.freeze({
  x: 0,
  y: 0,
  width: 1000,
  height: 700,
});

export function graphPointFromEvent(event) {
  const rect = els.graphSvg.getBoundingClientRect();
  const box = state.viewBox || DEFAULT_VIEW_BOX;
  if (rect.width > 0 && rect.height > 0) {
    return coreGraphPointFromEvent(els.graphSvg, box, event);
  }
  return {
    x:
      box.x +
      ((event.clientX - rect.left) / Math.max(1, rect.width)) * box.width,
    y:
      box.y +
      ((event.clientY - rect.top) / Math.max(1, rect.height)) * box.height,
  };
}

export function panViewBox(drag, event) {
  const rect = els.graphSvg.getBoundingClientRect();
  if (rect.width > 0 && rect.height > 0) {
    return corePanViewBox(
      els.graphSvg,
      {
        box: drag.origin,
        clientX: drag.startClient.x,
        clientY: drag.startClient.y,
      },
      event,
    );
  }
  const scaleX = drag.origin.width / Math.max(1, rect.width);
  const scaleY = drag.origin.height / Math.max(1, rect.height);
  return {
    ...drag.origin,
    x: drag.origin.x
      - (event.clientX - drag.startClient.x) * scaleX,
    y: drag.origin.y
      - (event.clientY - drag.startClient.y) * scaleY,
  };
}

export function zoomViewBox(event) {
  const rect = els.graphSvg.getBoundingClientRect();
  if (rect.width <= 0 || rect.height <= 0) {
    return fallbackZoomViewBox(event);
  }
  const delta = clamp(event.deltaY, -180, 180);
  return coreZoomViewBox(
    state.viewBox,
    {
      clientX: event.clientX,
      clientY: event.clientY,
      deltaY: delta * (80 / 180),
    },
    els.graphSvg,
    { width: 0 },
    {
      sensitivity: 0.0036,
      minimumWidth: 260,
      minimumMaximumWidth: 12000,
      maximumScale: 1,
    },
  );
}

export function fitBoundsToViewport(bounds) {
  const rect = els.graphSvg.getBoundingClientRect();
  if (!rect.width || !rect.height) return bounds;
  const graphAspect = bounds.width / bounds.height;
  const viewportAspect = rect.width / rect.height;
  if (graphAspect > viewportAspect) {
    const height = bounds.width / viewportAspect;
    return {
      x: bounds.x,
      y: bounds.y - (height - bounds.height) / 2,
      width: bounds.width,
      height,
    };
  }
  const width = bounds.height * viewportAspect;
  return {
    x: bounds.x - (width - bounds.width) / 2,
    y: bounds.y,
    width,
    height: bounds.height,
  };
}

export function applyViewBox() {
  const box = state.viewBox || DEFAULT_VIEW_BOX;
  applyCoreViewBox(
    els.graphSvg,
    {
      x: round(box.x),
      y: round(box.y),
      width: round(box.width),
      height: round(box.height),
    },
  );
}

function fallbackZoomViewBox(event) {
  const box = state.viewBox;
  const anchor = graphPointFromEvent(event);
  const factor = Math.exp(clamp(event.deltaY, -180, 180) * 0.0016);
  const width = clamp(box.width * factor, 260, 12000);
  const applied = width / box.width;
  return {
    x: anchor.x - (anchor.x - box.x) * applied,
    y: anchor.y - (anchor.y - box.y) * applied,
    width,
    height: box.height * applied,
  };
}

function clamp(value, minimum, maximum) {
  return Math.min(maximum, Math.max(minimum, value));
}
