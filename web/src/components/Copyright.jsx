import React from "react";
import { T } from "../lib/i18n.js";

// © The copyright line at the foot of every screen, sign-in included. The year is this year's, worked out when the
// page is drawn, so it moves on by itself on 1 January.
export default function Copyright() {
  return <footer className="copy">© {new Date().getFullYear()} {T("MarketNavi, a product of Angstrom Signals.")} {T("All rights reserved.")}</footer>;
}
