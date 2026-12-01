// The launch ID selects tab storage and a same-origin channel. Only the tab
// holds the bearer credential. Another open Explorer tab can answer a new tab.
const activeLaunch = "design-explorer.active-launch";
let channel;
let waiting;

function channelFor(launch) {
  const name = "design-explorer.session." + launch;
  if (channel?.name === name) return channel;
  channel?.close();
  channel = new BroadcastChannel(name);
  channel.addEventListener("message", ({ data }) => {
    const credential = sessionStorage.getItem(name);
    if (data?.request && !data.credential && credential) {
      channel.postMessage({ request: data.request, credential });
    }
  });
  return channel;
}

export function rememberSession(credential) {
  const launch = crypto.randomUUID();
  localStorage.setItem(activeLaunch, launch);
  sessionStorage.setItem(channelFor(launch).name, credential);
}

function tabCredential() {
  const launch = localStorage.getItem(activeLaunch);
  if (!launch) return null;
  const peers = channelFor(launch);
  const saved = sessionStorage.getItem(peers.name);
  if (saved) return saved;
  if (waiting?.launch === launch) return waiting.promise;
  const promise = new Promise(resolve => {
    const request = crypto.randomUUID();
    const finish = credential => {
      clearTimeout(timer);
      peers.removeEventListener("message", receive);
      resolve(credential);
    };
    const receive = ({ data }) => {
      if (data?.request !== request || typeof data.credential !== "string") return;
      sessionStorage.setItem(peers.name, data.credential);
      finish(data.credential);
    };
    const timer = setTimeout(() => finish(null), 1500);
    peers.addEventListener("message", receive);
    peers.postMessage({ request });
  });
  waiting = { launch, promise };
  return promise;
}

export async function sessionFetch(path, options = {}) {
  const url = new URL(path, location.origin);
  if (url.origin !== location.origin || !url.pathname.startsWith("/api/")) {
    throw new Error("Select an API on this Design Explorer origin.");
  }
  const headers = new Headers(options.headers);
  const credential = await tabCredential();
  if (credential) headers.set("Authorization", "Bearer " + credential);
  const response = await fetch(url.pathname + url.search, {
    // The URL above is confined to this origin. CORS mode retains the POST
    // Origin even when the document suppresses referrers in Firefox and WebKit.
    ...options, headers, mode: "cors", redirect: "error", credentials: "omit", cache: "no-store",
  });
  if (response.status === 401) location.replace("/launch");
  return response;
}
