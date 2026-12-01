// Only the dedicated launch page consumes a fragment. Article anchors belong to the reader.
(async () => {
  if (location.hash === "#open") history.replaceState(null, "", location.pathname);
  const ticket = document.documentElement.dataset.launchTicket;
  delete document.documentElement.dataset.launchTicket;
  if (!ticket) return;
  try {
    const response = await fetch("/api/design-explorer/session", {
      method: "POST", headers: { Authorization: "Bearer " + ticket },
      // CORS mode preserves the POST Origin under the page's no-referrer policy.
      mode: "cors", redirect: "error", credentials: "omit", cache: "no-store",
    });
    if (response.status === 403) {
      document.getElementById("launch-status").textContent =
        "The browser's origin check failed. Stop the server with Ctrl+C and reopen the new private launch file from ca browse in a browser that allows this local site.";
      return;
    }
    if (!response.ok) return;
    const { rememberSession } = await import("/assets/continuous-assurance/session.mjs");
    rememberSession((await response.json()).credential);
    location.replace("/");
  } catch {
    document.getElementById("launch-status").textContent =
      "The session could not open. Allow storage for this local site, stop the server with Ctrl+C, and run ca browse again.";
  }
})();
