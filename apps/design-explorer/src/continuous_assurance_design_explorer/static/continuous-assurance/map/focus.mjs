// Keep keyboard identity and text selection across map rendering, independent of labels.
const attributes = ['data-map-focus', 'data-toggle-facet', 'data-facet-header', 'data-map-edge-id'];
const selector = attributes.map(attribute => `[${attribute}]`).join(',');

function identity(element, root) {
  const attribute = attributes.find(name => element.hasAttribute(name));
  if (!attribute) return null;
  const scopes = [];
  for (let parent = element; parent && parent !== root; parent = parent.parentElement) {
    if (parent.hasAttribute('data-focus-scope')) scopes.push(parent.getAttribute('data-focus-scope'));
  }
  return JSON.stringify([attribute, element.getAttribute(attribute), scopes]);
}

export function captureFocus(root) {
  const element = root.ownerDocument.activeElement;
  if (!element || !root.contains(element)) return null;
  return { identity: identity(element, root), start: element.selectionStart,
    end: element.selectionEnd, direction: element.selectionDirection };
}

export function restoreFocus(root, saved) {
  if (!saved?.identity) return;
  const element = [...root.querySelectorAll(selector)].find(item => identity(item, root) === saved.identity);
  if (!element) return;
  element.focus({ preventScroll: true });
  if (typeof saved.start === 'number' && element.setSelectionRange) {
    element.setSelectionRange(saved.start, saved.end, saved.direction);
  }
}
