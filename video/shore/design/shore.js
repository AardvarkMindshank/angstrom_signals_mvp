const { chromium } = require("playwright"); const fs = require("fs");
(async () => { const b = await chromium.launch();
for (const [lay, W, H, box] of [["land", 1920, 1080, [120,150,600,812]], ["port", 1080, 1920, [180,210,720,974]]]) {
  const p = await b.newPage({ viewport: { width: W, height: H } });
  const spec = JSON.parse(fs.readFileSync(lay === "land" ? "shore_spec.json" : "shore_spec_port.json"));
  await p.goto("file://" + process.cwd() + "/shore.html"); await p.evaluate((s) => window.setup(s), spec); await p.waitForTimeout(300);
  for (const [k, t] of [["open", 3.5], ["cargo", 9.5], ["fx", 15.5]]) {
    await p.evaluate((t) => window.render(t), t);
    await p.evaluate(([box, show]) => { let i = document.getElementById("mockcook"); if (!i) { i = document.createElement("img"); i.id = "mockcook"; i.src = "cook.jpg";
      Object.assign(i.style, { position: "absolute", left: box[0] + "px", top: box[1] + "px", width: box[2] + "px", height: box[3] + "px", objectFit: "cover", borderRadius: "36px", zIndex: 5 }); document.getElementById("stage").appendChild(i);
      const s = document.createElement("div"); s.textContent = "Mock-up: sample numbers, the Cook's photo stands in for his clip"; Object.assign(s.style, { position: "absolute", left: "24px", bottom: "14px", font: "18px system-ui", color: "rgba(255,255,255,.6)", zIndex: 6 }); document.getElementById("stage").appendChild(s); }
      i.style.display = show ? "block" : "none"; }, [box, k === "open"]);
    await p.waitForTimeout(200);
    await p.screenshot({ path: `shore_${lay}_${k}.jpg`, type: "jpeg", quality: 88 });
  } }
await b.close(); })();
