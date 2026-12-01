function decodedFragment(hash) {
  if (typeof hash !== "string" || !hash.startsWith("#") || hash.length === 1) {
    return null;
  }
  try {
    return decodeURIComponent(hash.slice(1)) || null;
  } catch {
    return null;
  }
}

function revealFragment(
  root,
  hash,
  {
    beforeScroll = () => {},
    schedule = (callback) => requestAnimationFrame(callback),
  } = {},
) {
  const fragment = decodedFragment(hash);
  const target = fragment
    ? root.ownerDocument?.getElementById(fragment)
    : null;
  if (!target || !root.contains(target)) return false;
  if (target.dataset?.fragmentReveal !== undefined) target.hidden = false;
  beforeScroll(target);
  schedule(() => {
    target.scrollIntoView({ block: "start" });
    if (!target.matches("a, button, input, select, textarea, [tabindex]")) {
      target.setAttribute("tabindex", "-1");
    }
    target.focus({ preventScroll: true });
  });
  return true;
}

export { decodedFragment, revealFragment };
