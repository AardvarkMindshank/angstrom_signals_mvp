// Harness for canvas_map_check.js: the real MapStrip and MapButton on a stand-in Canvas page, fed the real map data.
import React from "react";
import { createRoot } from "react-dom/client";
import "../../src/style.css";
import MapStrip, { MapButton } from "../../src/components/MapStrip.jsx";
import { reportFocus } from "../../src/lib/mapfocus.js";

window.__focus = reportFocus;
function Page() {
  return (
    <div className="page latp" style={{ maxWidth: 1280, margin: "0 auto", padding: "0 16px" }}>
      <h1 className="ptitle">Canvas</h1>
      <div className="chips"><button type="button" className="on">Signal Groups</button><button type="button">Signal Sets</button><MapButton /></div>
      <div className="card" style={{ minHeight: 1400 }}>Editor stand-in</div>
      <MapStrip />
    </div>
  );
}
createRoot(document.getElementById("root")).render(<Page />);
