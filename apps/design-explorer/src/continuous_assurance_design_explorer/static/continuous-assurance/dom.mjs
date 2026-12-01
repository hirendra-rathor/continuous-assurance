function appendChildren(node, children) {
  for (const child of children.flat(Infinity)) {
    if (child === null || child === undefined || child === false) continue;
    node.append(
      child instanceof Node ? child : document.createTextNode(String(child)),
    );
  }
}

function element(tagName, options = {}, ...children) {
  const node = document.createElement(tagName);
  if (options.className) node.className = options.className;
  if (options.text !== undefined) node.textContent = String(options.text);
  if (options.id) node.id = options.id;
  if (options.href) node.href = options.href;
  if (options.type) node.type = options.type;
  if (options.hidden) node.hidden = true;
  for (const [name, value] of Object.entries(options.attrs || {})) {
    if (value !== null && value !== undefined) {
      node.setAttribute(name, String(value));
    }
  }
  for (const [name, value] of Object.entries(options.dataset || {})) {
    if (value !== null && value !== undefined) node.dataset[name] = String(value);
  }
  appendChildren(node, children);
  return node;
}

function button(text, options = {}) {
  return element("button", {
    ...options,
    type: options.type || "button",
    text,
  });
}

function link(text, href, options = {}) {
  return element("a", { ...options, href, text });
}

function isUnmodifiedClick(event) {
  return !event.button && !event.ctrlKey && !event.metaKey && !event.shiftKey && !event.altKey;
}

function replace(node, ...children) {
  node.replaceChildren();
  appendChildren(node, children);
  return node;
}

function wireTabKeyboard(tabButtons, activate) {
  const ids = [...tabButtons.keys()];
  for (const [id, tab] of tabButtons) {
    tab.addEventListener("keydown", (event) => {
      const index = ids.indexOf(id);
      let targetIndex = null;
      if (event.key === "ArrowLeft") targetIndex = (index - 1 + ids.length) % ids.length;
      if (event.key === "ArrowRight") targetIndex = (index + 1) % ids.length;
      if (event.key === "Home") targetIndex = 0;
      if (event.key === "End") targetIndex = ids.length - 1;
      if (targetIndex === null) return;
      event.preventDefault();
      const targetId = ids[targetIndex];
      activate(targetId);
      tabButtons.get(targetId).focus();
    });
  }
}

export {
  button,
  element,
  isUnmodifiedClick,
  link,
  replace,
  wireTabKeyboard,
};
