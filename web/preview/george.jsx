// 🧪 Design preview (30 Dec 2026): George's page with made-up holdings and cases (george.json), so it can be
// screenshotted on any screen size without signing in. Dev only: `npx vite` and open /preview/george.html.
import "./george_fetch.js";
import React from "react";
import { createRoot } from "react-dom/client";
import "../src/style.css";
import { applyTheme } from "../src/lib/theme.js";
import { shareSettings } from "../src/lib/account.js";
import George from "../src/pages/trade/George.jsx";

const q = new URLSearchParams(location.search);
if (q.get("night")) applyTheme({ ui_mode: "night" });
shareSettings({});
createRoot(document.getElementById("root")).render(<div className="shell"><main className="main"><div className="page trade"><div className="tk trfront"><div className="trtop"><h1>Trade</h1></div><George /></div></div></main></div>);
