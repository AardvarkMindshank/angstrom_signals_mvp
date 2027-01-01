import React from "react";
import Icon from "./Icon.jsx";
import { T } from "../lib/i18n.js";

// 🛟 A page that fails to draw shows this instead of taking the whole app down to a white page (3 Dec 2026: a Daily
// log day with a trade but no MarketNavi reading did). The header and menu stay; going to another page clears it.
export default class PageError extends React.Component {
  constructor(props) { super(props); this.state = { failed: false }; }
  static getDerivedStateFromError() { return { failed: true, offline: typeof navigator !== "undefined" && navigator.onLine === false }; }
  componentDidCatch(error, info) {
    console.error("Page error:", error, info && info.componentStack);
    // 6 Dec 2026: after an update, an open app can ask for a piece of the old build that's no longer there. One
    // automatic reload (at most once a minute) loads the new build instead of showing this card.
    if (navigator.onLine === false) return;                       // offline a reload would end at the browser's own error page (1 Jan 2027)
    const msg = String((error && error.message) || error || "");
    if (/dynamically imported module|Importing a module script failed|Loading chunk|ChunkLoadError|error loading dynamically/i.test(msg)) {
      try {
        const last = Number(sessionStorage.getItem("mn_chunk_reload") || 0);
        if (Date.now() - last > 60000) { sessionStorage.setItem("mn_chunk_reload", String(Date.now())); window.location.reload(); }
      } catch (e) { /* storage blocked: the card's Reload button still works */ }
    }
  }
  componentDidUpdate(prev) { if (prev.place !== this.props.place && this.state.failed) this.setState({ failed: false }); }
  render() {
    if (!this.state.failed) return this.props.children;
    return (
      <div className="page">
        <div className="card" style={{ maxWidth: 560, margin: "40px auto", textAlign: "center" }}>
          <p><Icon n="triangle-exclamation-point" size={28} /></p>
          <h2 style={{ margin: "6px 0" }}>{this.state.offline ? T("Your device is offline.") : T("Something went wrong showing this page.")}</h2>
          <p className="sub">{this.state.offline ? T("This page hasn't been opened on this device yet, so it needs a connection.") : T("Going back or reloading usually fixes it.")}</p>
          <div style={{ display: "flex", gap: 8, justifyContent: "center", flexWrap: "wrap" }}>
            <button type="button" className="ghost bordered" onClick={() => window.history.back()}><Icon n="arrow-left" size={16} /> {T("Back")}</button>
            <button type="button" className="primary" onClick={() => window.location.reload()}><Icon n="refresh-cw" size={16} /> {T("Reload")}</button>
          </div>
        </div>
      </div>
    );
  }
}
