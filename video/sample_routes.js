// Sample data for the training videos (6 Dec 2026): the demo account's Trade log and Journal are served from a made-up
// sample account (video/sample_tradelog.py, dated up to the recording day), and the Social panel from a few made-up
// members' comments, so those pages show what they look like in use. Nothing is written: saves are answered in place.
// A small "Sample data" tag sits in the corner of the picture whenever a page shows any of it (app_record.js).
const fs = require("fs");

const json = (route, body, headers = {}) => route.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify(body), headers });
const param = (u, k) => (new URL(u).searchParams.get(k) || "").replace(/^(eq|gte|lte|lt|gt|in|like)\./, "");

// The window a Journal query asks for: or=(and(opened_at.gte.X,opened_at.lt.Y),and(closed_at.gte.X,closed_at.lt.Y)).
function span(url) {
  const or = new URL(url).searchParams.get("or") || "";
  const m = or.match(/opened_at\.gte\.([^,)]+),opened_at\.lt\.([^,)]+)/);
  return m ? [m[1], m[2]] : null;
}

const MEMBERS = [
  ["Harbour Pilot", 340], ["Quartermaster K", 210], ["Sea Lion", 120], ["Northwind", 95], ["Deckhand Dee", 60],
];
// asset key, body, their own score (when they disagreed), how long ago (minutes)
const COMMENTS = [
  ["Crypto|bitcoin", "Agree on the downtrend, but the funding rates are cooling. Watching for a base before adding.", null, 14],
  ["Mood|crypto", "Headlines are worse than the price action. Fear this deep has been a decent spot to start a watchlist.", 10, 38],
  ["Stock|NVDA", "Too bearish for me: the earnings guide was strong. Holding my core position with a stop under the last low.", 25, 55],
  ["Crypto|solana", "Stretch at -70 on the daily. Not catching this knife, waiting for Flow to turn.", null, 80],
  ["Tides|macro", "Dollar strength is the story this week. Keeping risk small until the jobs report.", null, 125],
  ["Stock|TSLA", "Trend is the only green on my watchlist. Funnel flagged it on the 4-hour this morning.", null, 170],
  ["Crypto|ethereum", "ETH/BTC still weak. Rotation hasn't started yet in my view.", -40, 230],
];

module.exports = async function sampleRoutes(ctx, samplePath) {
  const S = JSON.parse(fs.readFileSync(samplePath, "utf8"));
  const now = Date.now();
  // Journal days
  await ctx.route(/\/rest\/v1\/journal_days/, (r) => {
    if (r.request().method() !== "GET") { const b = r.request().postDataJSON() || {}; return json(r, [Array.isArray(b) ? b[0] : b]); }
    const u = new URL(r.request().url());
    const lo = (u.searchParams.getAll("day").find((x) => x.startsWith("gte.")) || "gte.0000").slice(4);
    const hi = (u.searchParams.getAll("day").find((x) => x.startsWith("lte.")) || "lte.9999").slice(4);
    return json(r, S.days.filter((d) => d.day >= lo && d.day <= hi));
  });
  // Trades
  await ctx.route(/\/rest\/v1\/trade_connections/, (r) => json(r, S.conns));
  await ctx.route(/\/rest\/v1\/trade_insights/, (r) => {
    const d = S.docs[`${param(r.request().url(), "whose")}|${param(r.request().url(), "period")}`];
    return json(r, d ? [{ data: d, computed_at: S.computed_at }] : []);
  });
  await ctx.route(/\/rest\/v1\/trade_round_trips/, (r) => {
    const req = r.request(), u = new URL(req.url());
    let rows = S.trips.slice().sort((a, b) => (a.closed_at < b.closed_at ? 1 : -1));
    const copied = u.searchParams.get("copied");
    if (copied === "eq.true") rows = rows.filter((x) => x.copied);
    if (copied === "eq.false" || copied === "not.is.true") rows = rows.filter((x) => !x.copied);
    const cls = u.searchParams.get("asset_class"); if (cls) rows = rows.filter((x) => "eq." + x.asset_class === cls);
    const since = u.searchParams.get("closed_at"); if (since && since.startsWith("gte.")) rows = rows.filter((x) => x.closed_at >= since.slice(4));
    const w = span(req.url());
    if (w) rows = rows.filter((x) => (x.opened_at >= w[0] && x.opened_at < w[1]) || (x.closed_at >= w[0] && x.closed_at < w[1]));
    const lt = u.searchParams.get("opened_at"); if (lt && lt.startsWith("lt.")) rows = rows.filter((x) => x.opened_at < lt.slice(3));
    if (req.method() === "HEAD" || /count=exact/.test(req.headers()["prefer"] || "")) {
      return r.fulfill({ status: 200, contentType: "application/json", body: req.method() === "HEAD" ? "" : "[]", headers: { "content-range": `*/${rows.length}` } });
    }
    const range = (req.headers()["range"] || `0-${rows.length}`).split("-").map(Number);
    return json(r, rows.slice(range[0], range[1] + 1));
  });
  await ctx.route(/\/rest\/v1\/trade_snapshots/, (r) => {
    const ids = param(r.request().url(), "round_trip_id").replace(/[()]/g, "").split(",").map(Number);
    return json(r, S.snaps.filter((s) => ids.includes(s.round_trip_id)));
  });
  await ctx.route(/\/rest\/v1\/trade_open_positions/, (r) => json(r, S.open || []));
  await ctx.route(/\/rest\/v1\/(trade_notes|trade_reviews)/, (r) => json(r, []));
  // The Social panel: made-up members' comments (no real member's words or names in a film)
  await ctx.route(/\/rest\/v1\/rpc\/sentiment_comments/, (r) => json(r, COMMENTS.map(([key, body, alt, mins], i) => {
    const [name, social] = MEMBERS[i % MEMBERS.length];
    const at = new Date(now - mins * 60000).toISOString();
    return { asset_key: key, author_name: name, avatar_url: null, body, created_at: at, mine: false,
      responded_score: alt == null ? null : alt, responded_summary: null, id: 900000 + i, thumbs_up: (i * 7) % 9 + 1,
      thumbs_down: i % 3, my_vote: null, author_id: `sample-${i % MEMBERS.length}`, social_score: social, sentiment_at: at };
  })));
  await ctx.route(/\/rest\/v1\/rpc\/sentiment_replies/, (r) => json(r, [
    { id: 910001, comment_id: 900000, body: "Same here. The weekly is still holding its range.", created_at: new Date(now - 6 * 60000).toISOString(),
      author_name: MEMBERS[3][0], avatar_url: null, mine: false, thumbs_up: 2, thumbs_down: 0, my_vote: null, author_id: "sample-3", social_score: MEMBERS[3][1] },
  ]));
};
