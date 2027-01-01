import React, { useEffect, useState } from "react";
import { Rock, Rocks, rockCount } from "../../components/Rock.jsx";
import Icon, { Arrow, Emo, Lead, plain, Tile } from "../../components/Icon.jsx";
import { T, lang } from "../../lib/i18n.js";
import { call, whyFailed } from "../../lib/service.js";
import Mic from "../../components/Mic.jsx";
import { supabase, me } from "../../lib/supabase.js";
import { keepChoice } from "../../lib/account.js";
import { postComment } from "../../lib/assets.js";
import { signed } from "../../lib/format.js";
import StormTimeline from "./StormTimeline.jsx";
import Waves from "./WavesPhone.jsx";
import TidesHero from "./TidesHero.jsx";
import Failed from "../../components/Failed.jsx";

// 🌊 Tides: the macro picture. The sky and sea are drawn from the readings (calm to storm, the water level from the
// Tide's score); then the Navigator's factual note, your take, the storm-warnings calendar, the waves and the
// currents. The data service builds it from the snapshot the worker saves every 6 hours (service/tides_page.py).
const toStored = (shown) => Math.max(0, Math.min(100, Math.round((Number(shown) + 100) / 2)));

export default function Tides({ account }) {
  const saved = ((account && account.settings) || {}).tides_range;
  const [range, setRange] = useState(["3M", "6M", "1Y", "2Y"].includes(saved) ? saved : "1Y");
  const [d, setD] = useState(null);
  const [err, setErr] = useState(null), [round, setRound] = useState(0);
  useEffect(() => {
    let live = true;
    call(`/tides?lang=${lang}&range=${range}`).then((x) => live && setD(x))
      .then(() => live && setErr(null)).catch(async (e) => { const w = await whyFailed(e); if (live) setErr(w); });
    return () => { live = false; };
  }, [range, round]);
  const failed = err && <Failed what={T("Tides couldn't be read.")} why={err} again={() => setRound((n) => n + 1)} />;
  const pick = (r) => { setRange(r); keepChoice({ tides_range: r }); };
  if (err && !d) return <div className="page"><h1 className="ptitle"><Tile n="waves-horizontal" size={22} /> {T("Tides")}</h1>{failed}</div>;
  if (!d) return <div className="page"><h1 className="ptitle"><Tile n="waves-horizontal" size={22} /> {T("Tides")}</h1><div className="empty" style={{ height: 300 }}>{T("Loading…")}</div></div>;
  if (!d.ready) return <div className="page"><h1 className="ptitle"><Tile n="waves-horizontal" size={22} /> {T("Tides")}</h1><p className="sub">{T("Tides has not got enough data yet.")}</p></div>;
  const h = d.hero;
  return (
    <div className="page tidesp">
      <h1 className="ptitle"><Tile n="waves-horizontal" size={22} /> {T("Tides")}</h1>
      {failed}
      <TidesHero h={h} />

      <div className="tnoterow">
        <section className="tnote">
          <div className="rowtitle"><Icon n="compass" size={16} /> {T("Navigator")} · <span className="m">{T("today's note, facts only, written from the readings below")}</span></div>
          <ul>{d.note.map((l, i) => <li key={i}>{l}</li>)}</ul>
        </section>
        <Take since={d.since} score={d.tide_score} words={d.tide_words} />
      </div>

      {(d.timeline || []).length > 0 && (
        <section className="card">
          <h2><Rock size={16} /> {T("Rocks ahead: the macro calendar")}</h2>
          <p className="sub">{T("The next three weeks, placed by date, in your time zone.")}</p>
          <StormTimeline events={d.timeline} now={d.now} />
        </section>
      )}

      <section className="card">
        <div className="bar">
          <h2 style={{ margin: 0 }}><Icon n="activity" /> {T("The waves: each current's pull, and the Tide they make together")}</h2>
          <div className="chips right" role="group" aria-label={T("Time range")}>
            {d.ranges.map((r) => <button key={r} type="button" className={range === r ? "on" : ""} aria-pressed={range === r} onClick={() => pick(r)}>{r}</button>)}
          </div>
        </div>
        <Waves full={d.waves} phone={d.waves_phone} lanes={d.wave_lanes} alt={T("Each current and the Tide")} />
        <p className="sub">{T("Above a lane's line pulls towards risk-taking, below pulls away. The Tide line is the total: each family's average, weighted (money and rates 30%, growth and credit 30%, safe havens 20%, rotation 20%); the grey band is slack. Dashed lines mark past releases: red Fed rate decisions, amber CPI inflation, purple jobs reports. Drawn from the readings, nothing added.")}</p>
      </section>

      <section className="card">
        <h2><Icon n="compass" /> {T("The currents")}</h2>
        {d.families.map((f) => (
          <div key={f.name} className="tfam">
            <div className="rowtitle"><Emo e={f.icon} /> {plain(f.name)} <span className="m">({f.meta})</span></div>
            <div className="tcur">
              {f.cards.map((c) => c.none ? (
                <div key={c.name} className="tc mute" title={c.tip}><b><Emo e={c.icon} size={15} /> {plain(c.name)}</b><div className="m">{T("No data right now.")}</div></div>
              ) : (
                <div key={c.name} className={"tc" + (c.voting ? "" : " mute")} title={c.tip}>
                  <div className="tctop"><b><Emo e={c.icon} size={15} /> {plain(c.name)}</b><span className="num">{c.value}</span></div>
                  <div className="m">{c.band}</div>
                  <div className={c.tone}><Arrow a={c.arrow} /> {c.dir}</div>
                  <div className="m">{c.change}</div>
                  <Spark values={c.spark} tone={c.tone} />
                </div>
              ))}
            </div>
          </div>
        ))}
        {d.side.length > 0 && (
          <div className="tfam">
            <div className="rowtitle"><Icon n="telescope" size={16} /> {T("Also on the horizon (shown, not voting)")}</div>
            <div className="tcur">{d.side.map((s) => <div key={s.name} className="tc mute" title={s.tip}><b><Lead text={s.name} size={15} /></b><div className="num">{s.val}</div><div className="m">{s.meta}</div></div>)}</div>
          </div>
        )}
        <p className="sub" style={{ marginTop: 18 }}>{T("Readings from Yahoo Finance and FRED (St. Louis Fed), updated {stamp} UTC. Each current is scored against its own last 5 years; its pull is its 30-day move against the usual size of such a move. Macro conditions frame risk; they do not time trades, and a coin can rise on its own news while the tide goes out. Not advice.", { stamp: d.stamp })}</p>
      </section>
    </div>
  );
}

// The calendar's markers (macro_calendar.pennants): one or two rocks for notable and major, a square for extreme.
function Flags({ f }) {
  const s = String(f || "");
  if (s.includes("🟥")) return <Icon n="square" size={15} className="flagx" />;
  return <Rocks count={rockCount(s)} size={14} />;
}

// The last 30 days (the same days as the change shown above it), coloured like the card's reading: green when it
// pulls towards risk-taking, red when it pulls away, amber when flat (neutral).
function Spark({ values, tone }) {
  const v = (values || []).filter((x) => x != null && isFinite(x));
  if (v.length < 3) return null;
  const lo = Math.min(...v), hi = Math.max(...v), span = hi - lo || 1;
  const pts = v.map((x, i) => `${(i * 200 / (v.length - 1)).toFixed(1)},${(28 - (x - lo) / span * 26).toFixed(1)}`).join(" ");
  const colour = tone === "good" ? "var(--good)" : tone === "bad" ? "var(--bad)" : "var(--warn)";
  return <svg className="tspark" viewBox="0 0 200 30" preserveAspectRatio="none" aria-hidden="true"><polyline points={pts} fill="none" stroke={colour} strokeWidth="1.6" vectorEffect="non-scaling-stroke" /></svg>;
}

// 👍 / 👎 the Tide's current reading (on 👎 your own Tide score), and a short comment; both stay until the Tide changes.
function Take({ since, score, words }) {
  const [c, setC] = useState(null);
  const [alt, setAlt] = useState(0);
  const [text, setText] = useState("");
  const [msg, setMsg] = useState("");
  const load = () => supabase.rpc("tides_crowd", { p_since: since }).then(({ data }) => {
    const r = (data || [])[0] || {};
    setC({ up: +r.thumbs_up || 0, down: +r.thumbs_down || 0, mine: r.my_vote == null ? null : +r.my_vote, alt_count: +r.alt_count || 0,
      alt_avg: r.alt_avg == null ? null : Math.round((+r.alt_avg - 50) * 2), my_alt: r.my_alt == null ? null : Math.round((+r.my_alt - 50) * 2) });
    if (r.my_alt != null) setAlt(Math.round((+r.my_alt - 50) * 2));
  }).catch(() => setC({ up: 0, down: 0, mine: null }));
  useEffect(() => { if (since) load(); }, [since]);
  const vote = async (v, altScore) => {
    try {
      const u = await me();
      if (v !== 1 && v !== -1) await supabase.from("tides_votes").delete().eq("user_id", u.user.id).eq("since", since);
      else await supabase.from("tides_votes").upsert({ user_id: u.user.id, since, vote: v, alt_score: v === -1 && altScore != null ? toStored(altScore) : null }, { onConflict: "user_id,since" });
      load();
    } catch (e) { setMsg(T("That didn't save. Please try again.")); }
  };
  const comment = async (e) => {
    e.preventDefault(); if (!text.trim()) return;
    try { await postComment("Tides|macro", `${since}T00:00:00+00:00`, text, score, words); setText(""); setMsg(T("Comment posted. It shows in 💬 Social under 🌊 Tides.")); }
    catch (err) { setMsg(T("That didn't save. Please try again.")); }
  };
  return (
    <section className="ttake">
      <div className="rowtitle"><Icon n="thumbs-up" size={16} /> {T("Your take")} <span className="m">{T("on the Tide's current reading")}</span></div>
      {!c ? <p className="sub">{T("Loading…")}</p> : (
        <>
          <div className="bar">
            <button type="button" className={"ghost" + (c.mine === 1 ? " on" : "")} aria-pressed={c.mine === 1} onClick={() => vote(c.mine === 1 ? 0 : 1)}><Icon n="thumbs-up" size={16} /> {T("Agree")} · {c.up}</button>
            <button type="button" className={"ghost" + (c.mine === -1 ? " on" : "")} aria-pressed={c.mine === -1} onClick={() => vote(c.mine === -1 ? 0 : -1, alt)}><Icon n="thumbs-down" size={16} /> {T("Disagree")} · {c.down}</button>
          </div>
          {c.mine === -1 && (
            <div className="psub" style={{ marginTop: 10 }}>
              <span className="m">{T("Your own Tide score: −100 going out to +100 coming in")}</span>
              <div className="bar"><input type="range" min="-100" max="100" step="5" value={alt} onChange={(e) => setAlt(+e.target.value)} onMouseUp={() => vote(-1, alt)} onTouchEnd={() => vote(-1, alt)} aria-label={T("Your own Tide score")} style={{ flex: 1, accentColor: "var(--gold)" }} /><b className="num">{signed(alt)}</b></div>
            </div>
          )}
          {c.alt_count > 0 && <p className="m" style={{ margin: "8px 0 0" }}>{T("members' own score {s} (from {n} members)", { s: signed(c.alt_avg), n: c.alt_count })}</p>}
          <form className="cform" onSubmit={comment} style={{ marginTop: 12 }}>
            <input type="text" maxLength={160} value={text} onChange={(e) => setText(e.target.value)} placeholder={T("Add a short comment…")} aria-label={T("Your comment")} />
            <Mic value={text} onChange={setText} max={160} />
            <button type="submit" className="primary" disabled={!text.trim()}>{T("Post")}</button>
          </form>
          {msg && <p className="m">{msg}</p>}
        </>
      )}
    </section>
  );
}
