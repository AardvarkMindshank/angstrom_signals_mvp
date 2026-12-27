// Draws the coins as see-through pictures: node coins.js <folder> <width> <height> <frames> '{"cargo":["📦","$"],…}'
const { chromium } = require("playwright");
const fs = require("fs"), path = require("path");
(async () => {
  const [folder, w, h, n, spec] = process.argv.slice(2);
  const b = await chromium.launch().catch(() => chromium.launch({ channel: "chrome" }));
  const p = await b.newPage({ viewport: { width: Number(w), height: Number(h) } });
  await p.goto("file://" + path.join(__dirname, "coins.html"));
  await p.evaluate(([W, H]) => window.size(W, H), [Number(w), Number(h)]);
  for (const [name, sym] of Object.entries(JSON.parse(spec))) {
    fs.mkdirSync(path.join(folder, name), { recursive: true });
    for (let i = 0; i < Number(n); i++) {
      await p.evaluate(([t, s]) => window.coin(t, s), [i / (Number(n) - 1), sym]);
      await p.screenshot({ path: path.join(folder, name, `f${String(i).padStart(3, "0")}.png`), omitBackground: true });
    }
  }
  await b.close();
})().catch((e) => { console.error(e); process.exit(1); });
