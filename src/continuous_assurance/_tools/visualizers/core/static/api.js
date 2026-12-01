export async function fetchJson(url, options) {
  const response = await fetch(url, options);
  if (!response.ok) {
    let message = response.statusText || `HTTP ${response.status}`;
    try {
      const payload = await response.json();
      if (payload?.error) message = String(payload.error);
    } catch {
      // Proxies and infrastructure failures commonly return HTML or no body.
    }
    throw new Error(message);
  }
  return response.json();
}
