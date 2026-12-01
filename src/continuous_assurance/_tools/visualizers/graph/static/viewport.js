export const defaultViewBox = Object.freeze({
  x: 0,
  y: 0,
  width: 1000,
  height: 700,
});

export function applyViewBox(svg, viewBox = defaultViewBox) {
  svg.setAttribute(
    "viewBox",
    `${viewBox.x} ${viewBox.y} ${viewBox.width} ${viewBox.height}`,
  );
}

export function graphPointFromEvent(svg, viewBox, event) {
  const box = viewBox || defaultViewBox;
  const rect = svg.getBoundingClientRect();
  return {
    x: box.x + ((event.clientX - rect.left) / rect.width) * box.width,
    y: box.y + ((event.clientY - rect.top) / rect.height) * box.height,
  };
}

export function zoomViewBox(viewBox, event, svg, bounds, options = {}) {
  const delta = Math.max(-80, Math.min(80, event.deltaY));
  const scale = Math.exp(delta * (options.sensitivity || 0.0008));
  const rect = svg.getBoundingClientRect();
  const pointerX = (event.clientX - rect.left) / rect.width;
  const pointerY = (event.clientY - rect.top) / rect.height;
  const minimumWidth = options.minimumWidth || 200;
  const maximumWidth = Math.max(
    options.minimumMaximumWidth || 2000,
    bounds.width * (options.maximumScale || 50),
  );
  const width = Math.max(
    minimumWidth,
    Math.min(maximumWidth, viewBox.width * scale),
  );
  const height = width * (viewBox.height / viewBox.width);
  return {
    x: viewBox.x + (viewBox.width - width) * pointerX,
    y: viewBox.y + (viewBox.height - height) * pointerY,
    width,
    height,
  };
}

export function panViewBox(svg, drag, event) {
  const rect = svg.getBoundingClientRect();
  const deltaX = ((event.clientX - drag.clientX) / rect.width) * drag.box.width;
  const deltaY = ((event.clientY - drag.clientY) / rect.height) * drag.box.height;
  return {
    ...drag.box,
    x: drag.box.x - deltaX,
    y: drag.box.y - deltaY,
  };
}

export function pointInRect(point, rectangle) {
  return (
    point.x >= rectangle.x
    && point.x <= rectangle.x + rectangle.width
    && point.y >= rectangle.y
    && point.y <= rectangle.y + rectangle.height
  );
}

export function frameAtPoint(frames, point) {
  for (let index = frames.length - 1; index >= 0; index -= 1) {
    if (pointInRect(point, frames[index])) return frames[index];
  }
  return null;
}
