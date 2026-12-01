import React, { useEffect, useState } from "react";
import Icon from "../../components/Icon.jsx";
import { T, lang } from "../../lib/i18n.js";
import { pct } from "../../lib/format.js";
import { journalReviews, askJournalReview, todayIn, shiftDay, mondayOf, monthStart } from "../../lib/journal.js";
import { PURPOSE, PurposeIcon } from "./Purpose.jsx";
import { MK } from "../tradelog/TradesD.jsx";

// 📔 Journal › Review (29 Nov 2026, approved mock-up G): your week or month as a few charts (only those the data holds),
// with a headline, questions to think about, what's still gathering, and every past review. Written by itself each
// Monday morning (last week) and on the 1st (last month), with a bell and an email (journal_review.py); any other week
// or month can be asked for here.
const loc = () => ({ "zh-CN": "zh-CN", "pt-BR": "pt-BR", th: "th-TH-u-ca-gregory" }[lang] || lang || "en");
const fmt = (o, d) => new Intl.DateTimeFormat(loc(), { ...o, timeZone: "UTC" }).format(new Date(d + "T12:00:00Z"));
const periodLabel = (kind, start) => kind === "month" ? fmt({ month: "long", year: "numeric" }, start)
  : T("{a} to {b}", { a: fmt({ day: "numeric", month: "short" }, start), b: fmt({ day: "numeric", month: "short" }, shiftDay(start, 6)) });
const kindOf = (r) => (String(r.scope).endsWith("month") ? "month" : "week");

export default function Review({ account }) {
  const zone = account.zone, today = todayIn(zone);
  const [list, setList] = useState(null);
  const [kind, setKind] = useState("week");
  const [pick, setPick] = useState(null);           // week_start|scope of the review shown
  const [msg, setMsg] = useState("");
  const load = () => journalReviews().then(setList).catch(() => setList([]));
  useEffect(() => { load(); }, []);
  const waiting = (list || []).some((r) => r.review && r.review.pending);
  useEffect(() => { if (!waiting) return; const t = setInterval(load, 20000); return () => clearInterval(t); }, [waiting]);
  if (list === null) return <div className="empty">{T("Loading…")}</div>;
  const mine = list.filter((r) => kindOf(r) === kind);
  const shown = (pick && list.find((r) => `${r.week_start}|${r.scope}` === pick)) || mine[0] || null;
  const lastWeek = shiftDay(mondayOf(today), -7), lastMonth = monthStart(shiftDay(monthStart(today), -1));
  const ask = async (k, start) => {
    setMsg("");
    try { await askJournalReview(k, start, zone, lang); setMsg(T("Writing it now. It's usually ready in a few minutes.")); setPick(`${start}|journal:${k}`); setKind(k); load(); }
    catch (e) { setMsg(T("Could not ask for the review. Please try again.")); }
  };
  // Weeks and months you can ask for: the last 12 weeks and 6 months that have no review yet.
  const have = new Set(list.map((r) => `${r.week_start}|${r.scope}`));
  const choices = kind === "week"
    ? Array.from({ length: 12 }, (_, i) => shiftDay(lastWeek, -7 * i)).filter((d) => !have.has(`${d}|journal:week`))
    : Array.from({ length: 6 }, (_, i) => { let m = lastMonth; for (let j = 0; j < i; j++) m = monthStart(shiftDay(m, -1)); return m; }).filter((d) => !have.has(`${d}|journal:month`));
  return (
    <div className="rvwrap">
      <div className="rvtop">
        <div className="seg rvseg" role="group" aria-label={T("Week or month")}>
          {[["week", T("Week")], ["month", T("Month")]].map(([k, l]) => <button key={k} type="button" className={kind === k ? "on" : ""} aria-pressed={kind === k} onClick={() => { setKind(k); setPick(null); }}>{l}</button>)}
        </div>
        {choices.length > 0 && (
          <label className="rvask">{kind === "week" ? T("Write a review for") : T("Write a review for")}
            <select value="" onChange={(e) => e.target.value && ask(kind, e.target.value)} aria-label={T("Choose a week or month to review")}>
              <option value="">{kind === "week" ? T("Choose a week…") : T("Choose a month…")}</option>
              {choices.map((d) => <option key={d} value={d}>{periodLabel(kind, d)}</option>)}
            </select></label>
        )}
      </div>
      {msg && <p className="m rvmsg" role="status">{msg}</p>}
      {!shown ? (
        <div className="rvempty">
          <Icon n="compass" size={28} />
          <b>{kind === "week" ? T("Your first weekly review is written on Monday morning.") : T("Your first monthly review is written on the 1st.")}</b>
          <span className="m">{T("It reads your trades, their plans and your check-ins, and shows what stood out. You can also write one now.")}</span>
          <button type="button" className="primary" onClick={() => ask(kind, kind === "week" ? lastWeek : lastMonth)}>{kind === "week" ? T("Write last week's review") : T("Write last month's review")}</button>
        </div>
      ) : <OneReview row={shown} />}

      {mine.length > 0 && (
        <section className="rvpast">
          <span className="rvsect">{T("Past reviews")}</span>
          {list.map((r) => {
            const k = kindOf(r), id = `${r.week_start}|${r.scope}`, on = shown && id === `${shown.week_start}|${shown.scope}`;
            return (
              <button key={id} type="button" className={"rvitem" + (on ? " on" : "")} aria-current={on ? "true" : undefined} onClick={() => { setKind(k); setPick(id); window.scrollTo({ top: 0, behavior: "smooth" }); }}>
                <span className="rvline1"><span className={"rvkind " + k}>{k === "month" ? T("Month") : T("Week")}</span><b>{periodLabel(k, r.week_start)}</b></span>
                <span className="m">{r.review && r.review.pending ? T("Being written…") : lineOf(r.review)}</span>
              </button>
            );
          })}
        </section>
      )}
    </div>
  );
}

// One line for the list: the AI's, or plain words from the numbers.
function lineOf(rv) {
  if (!rv) return "";
  if (rv.words && rv.words.line) return rv.words.line;
  if (!rv.closed && !rv.checked_in) return T("A quiet one: no trades closed and no check-ins");
  if (rv.trading_days != null) return T("{closed} trades closed, {checked} of {traded} trading days checked in", { closed: rv.closed || 0, checked: rv.checked_in || 0, traded: rv.trading_days });
  return T("{closed} trades closed, {checked} days checked in", { closed: rv.closed || 0, checked: rv.checked_in || 0 });
}

export function OneReview({ row }) {
  const rv = row.review || {}, k = kindOf(row);
  if (rv.pending) return <div className="rvempty"><Icon n="loader" size={26} /><b>{T("Being written…")}</b><span className="m">{T("It's usually ready in a few minutes. This page updates by itself.")}</span></div>;
  const w = rv.words || {};
  const written = rv.written_at ? new Intl.DateTimeFormat(loc(), { weekday: "short", day: "numeric", month: "short" }).format(new Date(rv.written_at)) : "";
  const n = (rv.findings || []).length;
  const head = w.headline || (rv.closed || rv.checked_in
    ? rv.trading_days != null
      ? T("{closed} trades closed and {checked} of {traded} trading days checked in. {n} things stood out.", { closed: rv.closed || 0, checked: rv.checked_in || 0, traded: rv.trading_days, n })
      : T("{closed} trades closed and {checked} days checked in. {n} things stood out.", { closed: rv.closed || 0, checked: rv.checked_in || 0, n })
    : k === "month" ? T("A quiet month: no trades closed and no check-ins.") : T("A quiet week: no trades closed and no check-ins."));
  const questions = (w.questions && w.questions.length ? w.questions : (rv.findings || []).map((f) => QUESTION()[f.id]).filter(Boolean)).slice(0, 2);
  return (
    <>
      <div className="rvhead">
        <h2>{k === "month" ? periodLabel("month", row.week_start) : T("Week of {when}", { when: periodLabel("week", row.week_start) })}</h2>
        {written && <span className="m">{rv.auto ? T("Written {day} · sent to your email and the bell", { day: written }) : T("Written {day}", { day: written })}</span>}
      </div>
      <p className="rvlead">{head}</p>
      {n > 0 && <div className="rvgrid">{rv.findings.map((f) => <Finding key={f.id} f={f} title={(w.titles || {})[f.id]} />)}</div>}
      <div className="rvtwo">
        {questions.length > 0 && (
          <section className="rvq">
            <span className="rvqh"><Icon n="circle-question-mark" size={20} />{T("Questions to think about")}</span>
            {questions.map((q) => <p key={q}>{q}</p>)}
          </section>
        )}
        {(rv.gathering || []).length > 0 && (
          <section className="rvg">
            <b>{T("Still gathering")}</b>
            <div className="rvgr">
              {rv.gathering.map((g) => {
                const C = 2 * Math.PI * 26, part = Math.min(1, g.have / g.need);
                return (
                  <span key={g.id} className="rvgi" title={T("{n} of {of} needed before it counts", { n: g.have, of: g.need })}>
                    <span className="rvgring"><svg width="64" height="64" viewBox="0 0 64 64" aria-hidden="true"><circle cx="32" cy="32" r="26" fill="none" stroke="var(--ang-border)" strokeWidth="7" />
                      <circle cx="32" cy="32" r="26" fill="none" stroke="var(--gold)" strokeWidth="7" strokeLinecap="round" strokeDasharray={`${part * C} ${C}`} transform="rotate(-90 32 32)" /></svg><b>{g.have}/{g.need}</b></span>
                    <span className="m">{GATHER()[g.id]}</span>
                  </span>
                );
              })}
            </div>
          </section>
        )}
      </div>
    </>
  );
}

const GATHER = () => ({ sure: T("How sure you were vs result"), mood: T("Mood vs result"), holds: T("Hedges and long holds") });
const QUESTION = () => ({ ran_past: T("When a trade runs past its time, has its purpose changed?"), kept: T("What made the days you kept your course different?"),
  matrix: T("Which purposes suit which kind of market for you?"), tired: T("What would a Tired day look like with fewer trades?") });

function Evidence({ early }) {
  return <span className="rvev" title={early ? T("Early: not many trades or days yet") : T("Enough trades or days to show a pattern")}>
    <span className="rvevbars">{[1, 2, 3, 4, 5].map((i) => <i key={i} className={i <= (early ? 2 : 4) ? (early ? "e" : "on") : ""} />)}</span>{early ? T("early") : T("evidence")}</span>;
}

function Finding({ f, title }) {
  const plain = {
    ran_past: () => f.kind ? T("Your “{kind}” trades ran past their plan", { kind: PURPOSE()[f.kind][1] }) : T("{n} of {of} trades ran past their plan", { n: f.over, of: f.n }),
    kept: () => T("Days you kept your course, and how they went"), matrix: () => T("What you traded, and the market it met"), tired: () => T("Tired days against the rest"),
  }[f.id];
  return (
    <section className="rvcard">
      <div className="rvch"><h3>{title || (plain ? plain() : "")}</h3><Evidence early={f.early} /></div>
      {f.id === "ran_past" && <Dumbbells f={f} />}
      {f.id === "kept" && <Kept f={f} />}
      {f.id === "matrix" && <Matrix f={f} />}
      {f.id === "tired" && <Tired f={f} />}
    </section>
  );
}

function Dumbbells({ f }) {
  const max = Math.max(10, ...f.rows.map((r) => Math.max(r.plan, r.held)));
  const scale = Math.ceil(max / 10) * 10, P = (d) => `${(d / scale) * 100}%`;
  return (
    <div className="rvdb">
      {f.rows.map((r, i) => {
        const past = r.held > r.plan * 1.25, lo = Math.min(r.plan, r.held), hi = Math.max(r.plan, r.held);
        return (
          <div key={i} className="rvdbr" title={T("Planned {p} days, held {n}", { p: r.plan, n: r.held })}>
            <b>{r.name}</b>
            <span className="rvdbt"><span className={"rvdbl" + (past ? " past" : "")} style={{ left: P(lo), width: `calc(${P(hi)} - ${P(lo)})` }} />
              <span className="rvdbp" style={{ left: P(r.plan) }} /><span className={"rvdbh" + (past ? " past" : "")} style={{ left: P(r.held) }} /></span>
            <b className={r.res == null ? "m" : r.res >= 0 ? "good" : "bad"}>{r.res == null ? "—" : pct(r.res, 1)}</b>
          </div>
        );
      })}
      <div className="rvdbr rvaxis"><span /><span className="rvdbt">{[0, .25, .5, .75, 1].map((x) => <span key={x} style={{ left: `${x * 100}%` }}>{x === .25 ? T("{n} days", { n: scale * x }) : scale * x}</span>)}</span><span /></div>
      <div className="rvkey"><span><i className="hollow" />{T("Planned")}</span><span><i className="held" />{T("Held")}</span></div>
    </div>
  );
}

function Kept({ f }) {
  const g = f.groups, most = Math.max(1, ...["k", "p", "n"].map((k) => Math.abs(g[k].avg || 0)));
  const L = { k: T("Kept · {n} days", { n: g.k.days }), p: T("Partly · {n} days", { n: g.p.days }), n: T("Not kept · {n} days", { n: g.n.days }) };
  return (
    <div className="rvkept">
      {["k", "p", "n"].map((k) => {
        const v = g[k].avg, w = v == null ? 0 : (Math.abs(v) / most) * 45;
        return (
          <div key={k} className="rvkr">
            <span className="rvkl">{v != null && v < 0 ? <b className="bad">{pct(v, 1)}</b> : null}<span className={"rvkb neg s-" + k} style={{ width: v != null && v < 0 ? `${w * 2}%` : 0 }} /></span>
            <span className="rvkc">{L[k]}</span>
            <span className="rvkr2"><span className={"rvkb s-" + k} style={{ width: v != null && v >= 0 ? `${w * 2}%` : 0 }} />{v != null && v >= 0 ? <b className="good">{pct(v, 1)}</b> : v == null ? <span className="m">—</span> : null}</span>
          </div>
        );
      })}
      {f.early && <div className="rvprog"><span className="rvpb"><span style={{ width: `${(f.days / f.need) * 100}%` }} /></span><span className="m">{T("{n} of {of} days before it counts", { n: f.days, of: f.need })}</span></div>}
      <span className="m rvcap">{T("Average result of the trades you closed on those days, last 90 days.")}</span>
    </div>
  );
}

function Matrix({ f }) {
  const states = ["up", "mixed", "side", "down"];
  return (
    <div className="rvmx">
      <span /><>{states.map((s) => <span key={s} className={"rvmxh " + s}><Icon n={MK()[s][1]} size={14} tone={false} />{MK()[s][0]}</span>)}</>
      {f.rows.map((r) => (
        <React.Fragment key={r.kind}>
          <b className="rvmxk"><PurposeIcon kind={r.kind} size={15} />{PURPOSE()[r.kind][1]}</b>
          {states.map((s) => {
            const c = r.cells[s];
            if (!c || !c.n) return <span key={s} className="rvmxc" title={T("No trades")}><i className="none" /></span>;
            const size = 22 + Math.min(4, c.n) * 8, tone = c.avg >= 3 ? "g2" : c.avg >= 0 ? "g1" : c.avg > -3 ? "r1" : "r2";
            return <span key={s} className="rvmxc" title={T("{n} trades, average {avg}", { n: c.n, avg: pct(c.avg, 1) })}><i className={tone} style={{ width: size, height: size }}>{pct(c.avg, 1)}</i></span>;
          })}
        </React.Fragment>
      ))}
      <span className="m rvcap">{T("Circle size: number of trades. Colour: average result, green up, red down. Last 90 days.")}</span>
    </div>
  );
}

function Tired({ f }) {
  const row = (label, icon, x) => (
    <div className="rvtr">
      <span className="rvtl"><Icon n={icon} size={18} />{label}</span>
      <span className="rvtd">{Array.from({ length: Math.min(24, x.trades) }, (_, i) => <i key={i} className={i < x.planned ? "pl" : "np"} />)}</span>
      <span className="rvta">{T("{n} a day", { n: (x.trades / Math.max(1, x.days)).toFixed(1) })}</span>
    </div>
  );
  return (
    <div className="rvtired">
      {row(T("Tired"), "bed", f.tired)}
      {row(T("Other days"), "sun", f.other)}
      <div className="rvkey"><span><i className="pl" />{T("Trade with a take-profit or stop")}</span><span><i className="np" />{T("No take-profit or stop")}</span></div>
    </div>
  );
}
