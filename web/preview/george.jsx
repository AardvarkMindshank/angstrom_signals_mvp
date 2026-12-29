// 🧪 Design preview (30 Dec 2026): George's page with made-up holdings and cases (george.json), so it can be
// screenshotted on any screen size without signing in. Dev only: `npx vite` and open /preview/george.html.
import React from "react";
import { createRoot } from "react-dom/client";
import "../src/style.css";
import DATA from "./george.json";
import George from "../src/pages/trade/George.jsx";

const say = (x, status = 200) => new Response(JSON.stringify(x), { status, headers: { "Content-Type": "application/json" } });
const real = window.fetch, q = new URLSearchParams(location.search);
window.fetch = async (url, o) => {
  const u = String(url && url.url ? url.url : url);
  if (u.includes("/george/positions")) return say(q.get("old") ? { ...DATA.P, platforms: DATA.P.platforms.map((p, i) => ({ ...p, state: i ? "old" : "fresh" })) } : DATA.P);
  if (u.includes("/george/case")) { const s = new URL(u).searchParams, c = DATA.C[s.get("key")]; await new Promise((r) => setTimeout(r, q.get("slow") ? 6e5 : 150)); return q.get("fail") ? say({}, 500) : say(s.get("style") ? c : { ...c, case: null }); }
  if (u.includes("trade_plans")) return say(o && o.method === "POST" ? [] : []);
  return real(url, o);
};
if (q.get("night")) document.documentElement.classList.add("night");
createRoot(document.getElementById("root")).render(<div className="shell"><main className="main"><div className="page trade"><div className="tk trfront"><div className="trtop"><h1>Trade</h1></div><George /></div></div></main></div>);
