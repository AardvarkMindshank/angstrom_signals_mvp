// 🏮 Shore Leave's own screens (weekly_video.page puts this after the daily page's script): the same functions, the same
// sizes and type as the daily video, with this video's words. Everything not here is the daily page's.
buildScreens = function () { SPANS = []; };          // the quay is the background: no app screens behind

capCaption = function (seg) {
  const d = S.data;
  const titles = { welcome: ["Shore<br>leave", "Commodities &amp; currencies"], sign_cargo: ["Cargo on<br>the quay", "Gold · silver · oil · gas · copper"],
    sign_money: ["The money-<br>changer", "The dollar and the main currencies"], sign_news: ["Talk of the<br>harbour", "In the headlines"],
    sign_drivers: ["Below<br>deck", "What's in storage, who holds what"], sign_week: ["Next<br>week", "What's coming up"],
    signoff: ["Fair winds", "Back on deck tomorrow"] };
  const [k, s] = titles[seg.kind] || ["", ""];
  return `<div class="it kicker" style="font-size:${P ? 112 : 120}px">${k}</div><div class="it sub" style="font-size:${P ? 54 : 46}px;margin-top:22px">${s}</div>`;
};

const SHORE_GRID = "display:grid;grid-template-columns:1.75fr 1.15fr .95fr .95fr 2.1fr;align-items:center;column-gap:34px";
const tone = (v) => (flat(v) ? "#cbd5e1" : v > 0 ? "#34d399" : "#f87171");

function board(icon, title, rows, note) {
  const d = S.data;
  const lines = rows.map((c) => P
    ? `<div class="it card" style="display:flex;align-items:center;gap:22px;padding:18px 34px">
        <div style="flex:1"><div style="font-size:50px;font-weight:800;line-height:1.1">${esc(c.name)}</div>
        <div style="font-size:30px;color:var(--soft);font-weight:600;margin-top:2px">${esc(c.sub)}</div>
        <div style="font-size:42px;color:#e2e8f0;margin-top:4px">${esc(c.price)}</div></div>
        <div style="text-align:right;line-height:1.1"><div class="chg ${cls(c.week)}" style="font-size:46px">${pct(c.week)}</div>
        <div style="font-size:30px;color:var(--soft);font-weight:600">${esc(d.since_week)}</div>
        <div class="chg ${cls(c.month)}" style="font-size:46px;margin-top:10px">${pct(c.month)}</div>
        <div style="font-size:30px;color:var(--soft);font-weight:600">${esc(d.since_month)}</div></div>
        ${spark(c.spark, 190, 100, tone(c.month))}</div>`
    : `<div class="it card" style="${SHORE_GRID};padding:10px 36px">
        <div><div style="font-size:44px;font-weight:800;line-height:1.1">${esc(c.name)}</div>
        <div style="font-size:25px;color:var(--soft);font-weight:600;margin-top:3px;white-space:nowrap">${esc(c.sub)}</div></div>
        <div style="font-size:42px;color:#e2e8f0;font-variant-numeric:tabular-nums">${esc(c.price)}</div>
        <div class="chg ${cls(c.week)}" style="font-size:44px;text-align:right">${pct(c.week)}</div>
        <div class="chg ${cls(c.month)}" style="font-size:44px;text-align:right">${pct(c.month)}</div>
        <div>${lineFill(c.spark, tone(c.month))}</div></div>`).join("");
  const head = P ? "" : `<div class="it" style="${SHORE_GRID};padding:0 36px;font-size:26px;color:var(--soft);font-weight:700">
      <div></div><div>Close</div><div style="text-align:right;white-space:nowrap">${esc(d.since_week)}</div><div style="text-align:right;white-space:nowrap">${esc(d.since_month)}</div>
      <div style="text-align:center">Daily closes since ${esc(d.since_month.replace("Since ", ""))}</div></div>`;
  return heading(icon, title, z(18, 26)) + `<div class="grid" style="gap:${z(12, 16)}px">${head}${lines}</div>
    <div class="it" style="font-size:${z(26, 32)}px;color:var(--soft);font-weight:600;margin-top:${z(16, 24)}px;line-height:1.3">${note}</div>`;
}

const introOnly = (seg) => `<div style="text-align:center"><img class="it zoom" src="${S.data.brand.logo}" style="height:${z(700, 820)}px;max-width:100%;object-fit:contain"></div>`;
function shoreContent(seg) {
  const d = S.data, k = seg.kind;
  if (k === "intro") return introOnly(seg);
  if (k === "date") return `<div class="it" style="font-size:${z(120, 150)}px">${d.weather_icon}</div>
      <div class="it kicker" style="font-size:${z(104, 112)}px;margin-top:10px">${esc(d.date)}</div>
      <div class="it sub" style="font-size:${z(58, 70)}px;margin-top:34px;font-weight:700;color:#fff">${esc(d.headline)}</div>
      <div class="it sub" style="font-size:${z(38, 46)}px;margin-top:26px">Prices from ${esc(d.end)}'s close</div>`;
  if (k === "cargo") return board("📦", "Cargo on the quay", d.cargo, `One futures contract for each. Closes of ${esc(d.end)}. Your platform's price may differ.`);
  if (k === "money") return board("💱", "The money-changer", d.money, `Closes of ${esc(d.end)}. Colour shows direction, not good or bad.`);
  if (k === "news") return heading("📰", "Talk of the harbour", 34) + `<div class="grid" style="gap:${z(28, 34)}px">` + d.news.map((n) =>
      `<div class="it card" style="padding:${z("34px 44px", "44px 46px")};border-left:14px solid var(--teal)">
        <div style="font-size:${z(58, 66)}px;font-weight:900;line-height:1.1">“${esc(n.title)}”</div>
        <div style="font-size:${z(34, 42)}px;color:var(--soft);margin-top:18px">${esc(n.source)}</div>
        <div style="font-size:${z(38, 46)}px;font-weight:700;margin-top:18px">${esc(n.about)} <span class="chg ${cls(n.week)}">${pct(n.week)}</span> <span style="color:var(--soft);font-weight:500">${esc(d.since_week.replace("Since", "since"))}</span></div></div>`).join("") + "</div>";
  if (k === "drivers") return heading("🛢️", "Below deck", 34) + `<div class="grid" style="gap:${z(24, 30)}px">` + d.facts.map((f) =>
      `<div class="it card" style="padding:${z("28px 40px", "40px 44px")}"><div style="font-size:${z(50, 62)}px;font-weight:800;line-height:1.1">${esc(f.title)}</div>
        <div class="sub" style="font-size:${z(33, 42)}px;margin-top:14px">${esc(f.note)}</div></div>`).join("") + "</div>" +
      `<div class="it" style="font-size:${z(28, 34)}px;color:var(--soft);font-weight:600;margin-top:24px">Where things stood, not where prices go next.</div>`;
  if (k === "week") return heading("🧭", "Next week", 34) + `<div class="grid" style="gap:28px">` + (d.events.length ? d.events : [{ what: "A quiet week", when: "", why: "No big scheduled events." }]).map((e) =>
      `<div class="it card" style="padding:${z("30px 40px", "42px 46px")}"><div style="font-size:${z(36, 46)}px;color:var(--amber);font-weight:800">${e.later ? "After that: " : ""}${esc(e.when)}</div>
        <div style="font-size:${z(58, 76)}px;font-weight:800;margin-top:12px;line-height:1.08">${esc(e.what)}</div>
        ${e.why ? `<div class="sub" style="font-size:${z(36, 46)}px;margin-top:16px">${esc(e.why)}</div>` : ""}</div>`).join("") + "</div>";
  if (k === "close") return `<div style="text-align:center"><img class="it zoom" src="${d.brand.logo}" style="height:${z(500, 640)}px;max-width:100%;object-fit:contain">
      <div class="it sub" style="font-size:${z(44, 48)}px;white-space:nowrap;margin-top:${z(30, 50)}px;color:#fff;font-weight:700">Shore Leave · ${esc(d.date)}</div>
      <div class="it" style="display:inline-block;margin-top:${z(30, 44)}px;padding:${z("16px 40px", "20px 44px")};border-radius:999px;background:var(--teal);color:#170c07;font-weight:800;font-size:${z(44, 54)}px">${esc(d.brand.cta)}</div>
      <div class="it sub" style="font-size:${z(30, 40)}px;margin-top:${z(26, 40)}px;color:#e8d9c4">${esc(d.brand.domain)} · © ${d.brand.year} ${esc(d.brand.company)}<br>Readings describe markets. Not financial advice.</div></div>`;
  return "";
}
narrContent = shoreContent;

const dailyCover = buildCover;
buildCover = function (spec) {
  dailyCover(spec);
  const k = document.querySelector("#cover .kicker");
  if (k) k.innerHTML = P ? "Shore Leave" : "Shore<br>Leave";
  const date = document.querySelector("#cover .sub");
  if (date) date.insertAdjacentHTML("beforebegin", `<div class="sub" style="font-size:${P ? 54 : 54}px;margin-top:${P ? 14 : 18}px;color:#fff;font-weight:700">Commodities &amp; currencies</div>`);
};

// The quay fades back while there are words over it, so the lamp and the crane never cross the small print.
const dailyRender = window.render;
window.render = function (t) {
  dailyRender(t);
  if (!S) return;
  let k = 0;
  for (const s of S.segments) if (s.who === "narr") k = Math.max(k, Math.min(clamp((t - s.start + 0.4) / 0.5), clamp((s.end + 0.4 - t) / 0.5)));
  $("quay").style.opacity = String(1 - 0.75 * k);
};
