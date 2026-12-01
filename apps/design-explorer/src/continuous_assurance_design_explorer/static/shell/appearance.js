// Shared appearance preference for every Explorer page. Storage is optional.
(() => {
  const key = "design-explorer.appearance";
  const root = document.documentElement;
  const apply = value => {
    root.dataset.appearance = value === "light" ? "light" : "dark";
    root.style.colorScheme = root.dataset.appearance;
  };
  let saved;
  try { saved = localStorage.getItem(key); } catch { /* Use the default when storage is blocked. */ }
  apply(saved);
  document.addEventListener("DOMContentLoaded", () => {
    const button = document.getElementById("designExplorerAppearance");
    if (!button) return;
    const label = () => {
      const next = root.dataset.appearance === "dark" ? "light" : "dark";
      button.textContent = `${next === "light" ? "Light" : "Dark"} theme`;
      button.setAttribute("aria-label", `Switch to ${next} theme`);
    };
    button.addEventListener("click", () => {
      apply(root.dataset.appearance === "dark" ? "light" : "dark");
      try { localStorage.setItem(key, root.dataset.appearance); } catch { /* Switching still works for this page. */ }
      label();
    });
    label();
    window.addEventListener("storage", event => {
      if (event.key !== key) return;
      apply(event.newValue);
      label();
    });
  }, { once: true });
})();
