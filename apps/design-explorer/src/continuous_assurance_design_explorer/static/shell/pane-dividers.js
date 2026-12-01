const clamp = (value, min, max) => Math.max(min, Math.min(max, value));

function installDivider(side, { pane, min, max }, render) {
  const divider = document.createElement("div");
  divider.className = `design-explorer-pane-divider divider-${side}`;
  divider.tabIndex = 0;
  divider.setAttribute("role", "separator");
  divider.setAttribute("aria-orientation", "vertical");
  divider.setAttribute("aria-controls", pane.id);
  const label = pane.getAttribute("aria-label");
  divider.setAttribute("aria-label", label);
  divider.title = `Resize ${label}. Drag or use the left and right arrow keys. Double-click or press Enter to restore the default width.`;
  divider.setAttribute("aria-valuemin", min);
  if (side === "left") pane.after(divider);
  else pane.before(divider);

  const item = { side, divider, min, max };
  const storageKey = `design-explorer.pane-width.${pane.id}`;
  try {
    const saved = Number(sessionStorage.getItem(storageKey));
    if (Number.isFinite(saved) && saved >= min && saved <= max) item.preferred = saved;
  } catch { /* Browsing also works without session storage. */ }

  function setWidth(value) {
    item.preferred = clamp(Math.round(value), min, item.limit);
    render(item);
  }
  function remember() {
    try {
      if (item.preferred === undefined) sessionStorage.removeItem(storageKey);
      else sessionStorage.setItem(storageKey, item.preferred);
    } catch { /* The current width still applies. */ }
  }
  function reset() {
    item.preferred = undefined;
    render();
    remember();
  }

  const direction = side === "left" ? 1 : -1;
  let drag;
  divider.addEventListener("pointerdown", event => {
    if (event.button !== 0 || !event.isPrimary || drag) return;
    event.preventDefault();
    divider.focus({ preventScroll: true });
    divider.setPointerCapture(event.pointerId);
    drag = { id: event.pointerId, x: event.clientX, width: item.width };
  });
  divider.addEventListener("pointermove", event => {
    if (drag?.id !== event.pointerId) return;
    drag.nextWidth = drag.width + direction * (event.clientX - drag.x);
    drag.frame ??= requestAnimationFrame(() => {
      setWidth(drag.nextWidth);
      drag.frame = undefined;
    });
  });
  divider.addEventListener("lostpointercapture", event => {
    if (drag?.id !== event.pointerId) return;
    if (drag.frame !== undefined) {
      cancelAnimationFrame(drag.frame);
      setWidth(drag.nextWidth);
    }
    drag = null;
    remember();
  });
  divider.addEventListener("dblclick", reset);
  divider.addEventListener("keydown", event => {
    if (event.altKey || event.ctrlKey || event.metaKey || event.shiftKey) return;
    const step = 16 * direction;
    const widths = { ArrowLeft: item.width - step, ArrowRight: item.width + step, Home: min, End: item.limit };
    if (event.key !== "Enter" && !Object.hasOwn(widths, event.key)) return;
    event.preventDefault();
    if (event.key === "Enter") reset();
    else {
      setWidth(widths[event.key]);
      remember();
    }
  });
  return item;
}

// Side panes share a width budget so the main reading or graph pane stays usable.
export function installPaneDividers(layout, minCenterWidth, panes) {
  const dividers = ["left", "right"].filter(side => panes[side]).map(side => installDivider(side, panes[side], render));
  let visible = [], available = 0;

  function render(active) {
    const widths = visible.map(item => {
      // Moving a divider leaves the opposite pane in place.
      if (active && item !== active) return item.width;
      return item.preferred ?? item.defaultWidth;
    });
    if (visible.length === 2 && widths[0] + widths[1] > available) {
      // Only split the budget when the requested widths no longer fit together.
      const minimumLeft = Math.max(visible[0].min, available - widths[1]);
      const maximumLeft = Math.min(widths[0], available - visible[1].min);
      widths[0] = clamp(Math.floor(available * 0.45), minimumLeft, maximumLeft);
      widths[1] = available - widths[0];
    }
    const spare = available - widths.reduce((sum, width) => sum + width, 0);
    visible.forEach((item, index) => {
      const limit = clamp(widths[index] + spare, item.min, item.max);
      const width = clamp(widths[index], item.min, limit);
      if (item.limit !== limit) {
        item.limit = limit;
        item.divider.setAttribute("aria-valuemax", limit);
      }
      if (item.width !== width) {
        item.width = width;
        layout.style.setProperty(`--${item.side}-pane-width`, `${width}px`);
        item.divider.setAttribute("aria-valuenow", width);
        item.divider.setAttribute("aria-valuetext", `${width} pixels`);
      }
    });
  }

  function fit() {
    const style = getComputedStyle(layout);
    visible = dividers.filter(({ divider }) => divider.offsetWidth > 0);
    available = layout.clientWidth - minCenterWidth - visible.reduce((sum, { divider }) => sum + divider.offsetWidth, 0);
    for (const item of visible) {
      item.defaultWidth = parseFloat(style.getPropertyValue(`--${item.side}-pane-default`));
    }
    render();
  }

  const observedWidths = new WeakMap();
  let frame;
  const observer = new ResizeObserver(entries => {
    for (const { target, contentRect } of entries) {
      if (observedWidths.get(target) === contentRect.width) continue;
      observedWidths.set(target, contentRect.width);
      frame ??= requestAnimationFrame(() => { frame = undefined; fit(); });
    }
  });
  observer.observe(layout);
  for (const { divider } of dividers) observer.observe(divider);
  fit();
}
