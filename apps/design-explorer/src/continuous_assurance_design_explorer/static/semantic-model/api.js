import { sessionFetch } from "../continuous-assurance/session.mjs";
export async function fetchSemanticGraph() {
  const response = await sessionFetch("/api/semantic-model/graph", {
    headers: { Accept: "application/json" },
  });
  let payload;
  try {
    payload = await response.json();
  } catch {
    throw new Error(
      `The server returned ${response.status} without a JSON graph.`,
    );
  }
  if (!response.ok) {
    throw new Error(
      payload?.error || payload?.message || response.statusText,
    );
  }
  return payload;
}
