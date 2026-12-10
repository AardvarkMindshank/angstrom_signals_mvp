import { T } from "../../lib/i18n.js";

// 🧭 The voyage through the training (10 Dec 2026, the approved "Training videos map" mock-up): one route, leg by leg
// (a leg is a series: training_videos.py APP_SERIES has its videos, titles and lengths), each stop an icon and one
// line on what it covers. A stop has a kind so the route can carry more than videos later: "video" now; a "quiz"
// at the end of a leg, a "task" done in the app, an "award" when the training is complete (Angus, 10 Dec 2026).
// Each done stop is saved as "<kind>:<id>" in the account's settings (training_done), so every kind fits one list.
// Each icon is a Lucide name for <Icon> (web/scripts/icons.py copies them).
// A series that isn't listed here is added at the end, so a new video never goes missing.
export const ROUTE = () => [
  { leg: "start", stops: [
    { kind: "video", id: "g1-welcome", icon: "rocket", blurb: T("What MarketNavi reads, and where everything is.") },
    { kind: "video", id: "g2-snapshot", icon: "camera", blurb: T("The daily video, the Outlook, your Passage Plan and what changed.") },
    { kind: "video", id: "g3-watchlists", icon: "table", blurb: T("Trend, Stretch and Flow, and how to read the table.") },
    { kind: "video", id: "g4-search-alerts-help", icon: "search", blurb: T("Find anything with Ctrl K, set alerts and get help.") },
  ] },
  { leg: "asset", stops: [
    { kind: "video", id: "a1-asset-page", icon: "file-text", blurb: T("Everything about one asset on one page.") },
    { kind: "video", id: "a2-readings", icon: "chart-column", blurb: T("Each reading broken into its parts, with the last 30 days.") },
    { kind: "video", id: "a3-news-community", icon: "newspaper", blurb: T("Its news mood, its headlines, and what members are saying.") },
    { kind: "video", id: "a4-derivatives", icon: "coins", blurb: T("Funding, open interest, liquidations and options: where the money sits.") },
    { kind: "video", id: "a5-conditions-activity", icon: "list-checks", blurb: T("Conditions, your own Sets on this asset, and your activity.") },
  ] },
  { leg: "charts", stops: [
    { kind: "video", id: "c1-charts", icon: "chart-candlestick", blurb: T("Just the price, or every candle and every line.") },
    { kind: "video", id: "c2-indicators-sonar", icon: "circle-dot", blurb: T("Pick indicators; Sonar shows where price turned before.") },
    { kind: "video", id: "c3-drawing", icon: "pen-tool", blurb: T("Lines, shapes, a pen and a highlighter.") },
    { kind: "video", id: "c4-levels-ladders", icon: "list-ordered", blurb: T("Support and resistance zones, and laddered entries.") },
  ] },
  { leg: "markets", stops: [
    { kind: "video", id: "t1-tides", icon: "waves-horizontal", blurb: T("Is money moving towards risk, or away from it?") },
    { kind: "video", id: "t2-calendar-waves", icon: "cloud-lightning", blurb: T("The big scheduled releases, and how the currents moved around them.") },
    { kind: "video", id: "t3-currents", icon: "arrow-right-left", blurb: T("The big money flows, each against its last 5 years.") },
    { kind: "video", id: "t4-market-sentiment", icon: "gauge", blurb: T("The news mood of each market, from −100 to +100.") },
  ] },
  { leg: "ripples", stops: [
    { kind: "video", id: "r1-ripples", icon: "radar", blurb: T("Every story the moment it lands, and which assets it touches.") },
    { kind: "video", id: "r2-your-assets", icon: "user-round", blurb: T("Your positions and watchlist beside the pond.") },
    { kind: "video", id: "r3-finding-stories", icon: "scan-search", blurb: T("Search by asset, outlet, topic or words.") },
    { kind: "video", id: "r4-replay", icon: "rotate-ccw", blurb: T("Go back up to 7 days and watch the news unfold.") },
  ] },
  { leg: "journal", stops: [
    { kind: "video", id: "j1-journal", icon: "book-open", blurb: T("Your trading day: the plan, your trades and an evening check-in.") },
    { kind: "video", id: "j2-daily-log", icon: "calendar-days", blurb: T("Chart today's course, and check in that evening.") },
    { kind: "video", id: "j3-trade-log", icon: "arrow-up-right", blurb: T("Connect a platform read-only; each trade against its plan.") },
  ] },
  { leg: "canvas", stops: [
    { kind: "video", id: "v1-canvas", icon: "layout-grid", blurb: T("Build your own readings and checks, and test them.") },
    { kind: "video", id: "v2-groups", icon: "layers", blurb: T("Combine signals into one score.") },
    { kind: "video", id: "v3-sets", icon: "square-check", blurb: T("A Yes/No check: the lines that must all hold.") },
    { kind: "video", id: "v4-radar", icon: "scan-search", blurb: T("Run a Set over your watchlist, now or on a schedule.") },
    { kind: "video", id: "v5-funnels", icon: "funnel", blurb: T("Narrow a market down in stages, by itself.") },
    { kind: "video", id: "v6-soundings", icon: "audio-waveform", blurb: T("Which conditions held up on history.") },
  ] },
  { leg: "around", stops: [
    { kind: "video", id: "u1-social", icon: "message-circle", blurb: T("Comments, the chat and the crew.") },
    { kind: "video", id: "u2-navigator", icon: "sparkles", blurb: T("Ask about any reading, page or idea.") },
    { kind: "video", id: "u3-settings", icon: "settings", blurb: T("Language, day or night, alerts and emails.") },
  ] },
];

// The route joined to the videos (titles, lengths, links) from help/<lang>.json.
export function voyage(series) {
  const by = Object.fromEntries((series || []).map((s) => [s.key, s]));
  const legs = [];
  const seen = new Set();
  for (const { leg, stops } of ROUTE()) {
    const s = by[leg];
    if (!s) continue;
    seen.add(leg);
    const vids = Object.fromEntries(s.videos.map((v) => [v.slug, v]));
    const out = stops.map((x) => (x.kind === "video" ? (vids[x.id] ? { ...x, video: { ...vids[x.id], series: leg }, title: vids[x.id].title, length: vids[x.id].length } : null) : x)).filter(Boolean);
    for (const v of s.videos) if (!stops.some((x) => x.id === v.slug)) out.push({ kind: "video", id: v.slug, icon: "circle-play", blurb: "", video: { ...v, series: leg }, title: v.title, length: v.length });
    legs.push({ key: leg, name: s.name, stops: out });
  }
  for (const s of series || []) {
    if (seen.has(s.key)) continue;
    legs.push({ key: s.key, name: s.name, stops: s.videos.map((v) => ({ kind: "video", id: v.slug, icon: "circle-play", blurb: "", video: { ...v, series: s.key }, title: v.title, length: v.length })) });
  }
  return legs;
}

export const secs = (l) => { const [m, s] = String(l || "0:00").split(":").map(Number); return (m || 0) * 60 + (s || 0); };
