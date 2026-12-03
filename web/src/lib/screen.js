// 🖥️ Pop-out screens (Angus and Drew, 3 Dec 2026): the Pro chart or Ripples in a window of their own, say full screen on
// a second monitor. The window is this same app on this same site, so it shares the sign-in with no second login, and
// it hears the main window over a BroadcastChannel (tabs of one site talking to each other, nothing leaves the
// browser): when an asset page opens in any MarketNavi tab, a chart screen that follows switches to that asset.

const CHANNEL = "mn-screen";
let chan = null;
const channel = () => {
  if (chan || typeof BroadcastChannel === "undefined") return chan;
  try { chan = new BroadcastChannel(CHANNEL); } catch (e) { chan = null; }
  return chan;
};

// The asset page says which asset it shows.
export function announce(assetKey) {
  const c = channel(); if (!c || !assetKey) return;
  try { c.postMessage({ type: "asset", key: assetKey, at: Date.now() }); } catch (e) { /* closed */ }
}

// A screen hears it; returns a function that stops listening.
export function listen(fn) {
  const c = channel(); if (!c) return () => {};
  const on = (e) => { if (e && e.data && e.data.type === "asset" && typeof e.data.key === "string") fn(e.data.key); };
  c.addEventListener("message", on);
  return () => c.removeEventListener("message", on);
}

// Open (or bring back) the screen window. One window per kind: opening again reuses it and moves it to this asset.
export function popOut(kind, key) {
  const url = `${window.location.pathname}${window.location.search}#screen/${kind}${key ? "/" + encodeURIComponent(key) : ""}`;
  const w = window.open(url, "mn-screen-" + kind, "popup,width=1600,height=960");
  if (w) { try { w.focus(); } catch (e) { /* another window's choice */ } }
  if (key && kind === "chart") announce(key);
  return !!w;
}
