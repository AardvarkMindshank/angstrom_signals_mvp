// 🧪 Design preview (23 Dec 2026): the Trade page's held positions with made-up data, in every state, so a page can be
// screenshotted and reviewed on an iPhone size without signing in. Dev only: `npx vite` and open /preview/held.html.
import React from "react";
import { createRoot } from "react-dom/client";
import "../src/style.css";
import { Manage, TicketLoading } from "../src/pages/trade/TradeTicket.jsx";

const days = [];
for (let i = 0; i < 160; i++) { const d = new Date(Date.UTC(2026, 6, 15) + i * 864e5); days.push(d.toISOString().slice(0, 10)); }
const c = days.map((_, i) => 2900 - i * 9 + Math.sin(i / 6) * 120);
const ctx = { kind: "crypto", price: 1474, chart: { t: days, c }, held_chart: { t: days, c }, platforms: [], account: { at: new Date().toISOString() }, demo: null };
const holding = [
  { platform: "etoro", position_id: "a1", direction: "long", entry: 2473, value: 10.75, invested: 18.5, units: 0.0075, opened_at: "2026-10-02T09:00:00Z", stop: null, target: null },
  { platform: "etoro", position_id: "a2", direction: "long", entry: 2713, value: 2.74, invested: 5.0, units: 0.0018, opened_at: "2026-07-20T09:00:00Z", stop: null, target: null },
  { platform: "etoro_demo", position_id: "d1", direction: "long", entry: 1520, value: 98.0, invested: 100, units: 0.066, opened_at: "2026-12-10T09:00:00Z", stop: 1380, target: 1720, current: 1474 },
  { platform: "etoro_demo", position_id: "d2", direction: "long", entry: 1610, value: 45.8, invested: 50, units: 0.031, opened_at: "2026-11-25T09:00:00Z", stop: 1350, target: null, current: 1474 },
];
const params = new URLSearchParams(location.search);
createRoot(document.getElementById("root")).render(params.get("loading") ? <div className="page"><TicketLoading /></div> :
  <div className="tk-page" style={{ padding: 16 }}>
    <Manage ctx={ctx} assetKey="Crypto|ethereum" holding={params.get("real") ? holding.slice(0, 2) : holding} pending={params.get("orders") ? [[1490, 1340, 221.6, 1720], [1490, 1340, 443.2, null], [1460, 1310, 443.2, 1720], [1460, 1310, 886.39, null], [1430, 1280, 664.8, 1720], [1430, 1280, 1330, null]]
      .map(([price, stop, amount, target], i) => ({ order_id: 100 + i, side: "long", price, stop, amount, target })) : []}
      head={(t) => <h2>Ethereum · {t}</h2>} onNew={() => {}} onReload={() => {}} which={null} onWhich={() => {}} view={null} />
  </div>);
