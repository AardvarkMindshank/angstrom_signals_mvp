import React from "react";
import { createRoot } from "react-dom/client";
import App from "./App.jsx";
import Freshness from "./components/Freshness.jsx";
import "./style.css";

// Freshness (pull to refresh, "a new version is ready") sits beside the app on every screen, sign-in included.
createRoot(document.getElementById("root")).render(<><App /><Freshness /></>);
