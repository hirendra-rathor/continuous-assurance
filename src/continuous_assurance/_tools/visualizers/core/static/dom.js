const svgNamespace = "http://www.w3.org/2000/svg";

export function svgEl(name, attributes = {}) {
  const element = document.createElementNS(svgNamespace, name);
  for (const [key, value] of Object.entries(attributes)) {
    if (value != null) element.setAttribute(key, String(value));
  }
  return element;
}

export function elementByData(root, selector, attribute, value) {
  return [...root.querySelectorAll(selector)]
    .find((element) => element.getAttribute(attribute) === value);
}
