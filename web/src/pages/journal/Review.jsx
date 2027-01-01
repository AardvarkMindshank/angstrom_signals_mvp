import NotTaken from "./NotTaken.jsx";
import React, { useEffect, useState } from "react";
import Icon from "../../components/Icon.jsx";
import { T, lang } from "../../lib/i18n.js";
import { pct } from "../../lib/format.js";
import { journalReviews, journalDays, saveJournalDay, blankDay, PLAN_MAX, todayIn, shiftDay, mondayOf, monthStart } from "../../lib/journal.js";
import { PURPOSE, PurposeIcon } from "./Purpose.jsx";
import { MK } from "../tradelog/TradesD.jsx";
import { whyFailed } from "../../lib/service.js";
import Failed from "../../components/Failed.jsx";
import { extra } from "../../lib/store.js";

// 📔 Journal › Review (29 Nov 2026, approved mock-up G): your week or month as a few charts (only those the data holds),
// with a headline, questions to think about, what to carry into the next week, what's still gathering, and every review.
// Written by themselves (1 Dec 2026), never asked for: each week's the Monday after and each month's on the 1st, from
// 06:00 in your time zone, with a bell and an email; the last 12 weeks and 6 months are filled in (journal_review.py).
// Every week or month shows where it stands: on its way, being written, ready, or "you didn't trade" (no trading day
// of your own: lib/days.js), or "only copied trades".
const loc = () => ({ "zh-CN": "zh-CN", "pt-BR": "pt-BR", th: "th-TH-u-ca-gregory" }[lang] || lang || "en");
const fmt = (o, d) => new Intl.DateTimeFormat(loc(), { ...o, timeZone: "UTC" }).format(new Date(d + "T12:00:00Z"));
export const periodLabel = (kind, start) => kind === "month" ? fmt({ month: "long", year: "numeric" }, start)
  : T("{a} to {b}", { a: fmt({ day: "numeric", month: "short" }, start), b: fmt({ day: "numeric", month: "short" }, shiftDay(start, 6)) });
const kindOf = (r) => (String(r.scope).endsWith("month") ? "month" : "week");
const WEEKS = 12, MONTHS = 6;
// The day after a period ends: its review is due from 06:00 that day.
const nextStart = (kind, start) => (kind === "week" ? shiftDay(start, 7) : monthStart(shiftDay(start, 32)));
const hourIn = (zone) => { try { return Number(new Intl.DateTimeFormat("en-GB", { hour: "2-digit", hourCycle: "h23", timeZone: zone }).format(new Date())); } catch (e) { return new Date().getHours(); } };

// The weeks (or months) shown, newest first: the one under way, then the finished ones.
export function slotsOf(kind, today) {
  if (kind === "week") return Array.from({ length: WEEKS + 1 }, (_, i) => shiftDay(mondayOf(today), -7 * i));
  const out = [monthStart(today)];
  for (let i = 0; i < MONTHS; i++) out.push(monthStart(shiftDay(out[out.length - 1], -1)));
  return out;
}

// Where one week or month stands: "coming" (under way, or finished but not due until 06:00), "writing", "empty"
// (no trading day of yours, or only copied trades) or "ready".
export function stateOf(kind, start, row, today, hour) {
  const due = nextStart(kind, start);
  if (today < due || (today === due && hour < 6)) return start <= today && today < due ? "under" : "soon";
  if (!row || !row.review || row.review.pending) return "writing";
  return row.review.empty ? "empty" : "ready";
}

const STATE_WORDS = (kind, st, rv) => ({
  under: kind === "week" ? T("This week's review arrives Monday morning.") : T("This month's review arrives on the 1st."),
  soon: kind === "week" ? T("Arrives this morning, from 06:00.") : T("Arrives this morning, from 06:00."),
  writing: T("Being written now. Usually ready within a few minutes."),
  empty: rv && rv.reason === "copied"
    ? (kind === "week" ? T("Only copied trades this week. They follow someone else's decisions, so there's nothing of yours to review.")
      : T("Only copied trades this month. They follow someone else's decisions, so there's nothing of yours to review."))
    : (kind === "week" ? T("You didn't trade this week.") : T("You didn't trade this month.")),
}[st]);
const STATE_ICON = { under: "clock", soon: "clock", writing: "loader", empty: "coffee", ready: "compass" };

export default function Review({ account }) {
  const zone = account.zone, today = todayIn(zone), hour = hourIn(zone);
  const [list, setList] = useState(null);
  const [kind, setKind] = useState("week");
  const [pick, setPick] = useState(null);           // the start of the week or month shown
  const [bad, setBad] = useState(null);
  const load = () => journalReviews().then((l) => { setList(l); setBad(null); }).catch(async (e) => setBad(await whyFailed(e)));
  useEffect(() => { load(); }, []);
  const rows = new Map((list || []).map((r) => [`${kindOf(r)}|${r.week_start}`, r]));
  const slots = slotsOf(kind, today).map((start) => {
    const row = rows.get(`${kind}|${start}`) || null;
    return { start, row, st: stateOf(kind, start, row, today, hour) };
  });
  const writing = ["week", "month"].some((k) => slotsOf(k, today).some((st) => stateOf(k, st, rows.get(`${k}|${st}`), today, hour) === "writing"));
  useEffect(() => { if (!writing) return; const t = setInterval(load, 20000); return () => clearInterval(t); }, [writing]);
  if (list === null && bad) return <Failed what={T("Your reviews couldn't be read.")} why={bad} again={() => { setBad(null); load(); }} />;
  if (list === null) return <div className="empty">{T("Loading…")}</div>;
  // shown: the one picked, else the newest ready, else the newest finished
  const shown = slots.find((x) => x.start === pick) || slots.find((x) => x.st === "ready") || slots.find((x) => x.st !== "under") || slots[0];
  const title = kind === "month" ? periodLabel("month", shown.start) : T("Week of {when}", { when: periodLabel("week", shown.start) });
  return (
    <div className="rvwrap">
      <div className="rvtop">
        <div className="seg rvseg" role="group" aria-label={T("Week or month")}>
          {[["week", T("Week")], ["month", T("Month")]].map(([k, l]) => <button key={k} type="button" className={kind === k ? "on" : ""} aria-pressed={kind === k} onClick={() => { setKind(k); setPick(null); }}>{l}</button>)}
        </div>
      </div>
      {shown.st === "ready" ? <OneReview row={shown.row} today={today} /> : (
        <>
          <div className="rvhead"><h2>{title}</h2></div>
          <div className="rvempty">
            <Icon n={STATE_ICON[shown.st]} size={28} />
            <b>{STATE_WORDS(kind, shown.st, shown.row && shown.row.review)}</b>
            {shown.st === "empty" && (!shown.row.review.reason || shown.row.review.reason === "none") &&
              <span className="m">{T("No trade of your own opened or closed, and no course charted, so there's nothing to review.")}</span>}
            {(shown.st === "under" || shown.st === "soon") && <span className="m">{T("It reads your trades, their plans and your check-ins, and shows what stood out. You'll get a note in the bell and an email.")}</span>}
          </div>
        </>
      )}

      <section className="rvpast">
        <span className="rvsect">{kind === "week" ? T("Every week") : T("Every month")}</span>
        {slots.map(({ start, row, st }) => {
          const on = start === shown.start;
          return (
            <button key={start} type="button" className={"rvitem s-" + st + (on ? " on" : "")} aria-current={on ? "true" : undefined}
              onClick={() => { setPick(start); window.scrollTo({ top: 0, behavior: "smooth" }); }}>
              <span className="rvline1"><span className={"rvkind " + kind}>{kind === "month" ? T("Month") : T("Week")}</span><b>{periodLabel(kind, start)}</b></span>
              <span className="m rvstate"><Icon n={STATE_ICON[st]} size={14} tone={false} />{st === "ready" ? lineOf(row.review) : STATE_WORDS(kind, st, row && row.review)}</span>
            </button>
          );
        })}
      </section>
      <NotTaken />
    </div>
  );
}

// One line for the list: the AI's, or plain words from the numbers.
export function lineOf(rv) {
  if (!rv) return "";
  if (rv.words && rv.words.line) return rv.words.line;
  if (!rv.closed && !rv.checked_in) return T("A quiet one: no trades closed and no check-ins");
  if (rv.trading_days != null) return T("{closed} trades closed, {checked} of {traded} trading days checked in", { closed: rv.closed || 0, checked: rv.checked_in || 0, traded: rv.trading_days });
  return T("{closed} trades closed, {checked} days checked in", { closed: rv.closed || 0, checked: rv.checked_in || 0 });
}

export function OneReview({ row, today }) {
  const rv = row.review || {}, k = kindOf(row);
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
        {written && <span className="m">{rv.rewritten ? T("Written again {day}: trades arrived after the first one", { day: written })
          : rv.auto ? T("Written {day} · sent to your email and the bell", { day: written }) : T("Written {day}", { day: written })}</span>}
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
        <Carry ids={(rv.findings || []).map((f) => f.id)} kind={k} today={today} />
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

// What to carry into the next week or month, for each finding: a course point the member can add to today's course
// with one tap (fixed words, not the AI's: the AI never tells anyone what to do).
const CARRY = () => ({ ran_past: T("Close each trade by its out-by time, or give it a new plan"), kept: T("Chart my course before my first trade"),
  matrix: T("Check the market sentiment before choosing a trade's purpose"), tired: T("On a Tired day, keep to fewer trades") });

function Carry({ ids, kind, today }) {
  const points = ids.map((id) => CARRY()[id]).filter(Boolean).slice(0, 2);
  const [row, setRow] = useState(null);
  const [busy, setBusy] = useState(false), [msg, setMsg] = useState("");
  useEffect(() => { if (points.length && today) extra(journalDays(today, today).then((d) => setRow(d[today] || blankDay(today)))); }, [today]);
  if (!points.length || !today) return null;
  const plan = (row && row.plan) || [];
  const add = async (t) => {
    if (!row || plan.length >= PLAN_MAX) return;
    setBusy(true);
    try { setRow(await saveJournalDay(row, { ...row, plan: [...plan, { t, s: null }] }, false)); setMsg(""); } catch (e) { setMsg(T("That didn't save. Please try again.")); }
    setBusy(false);
  };
  return (
    <section className="rvq rvcarry">
      <span className="rvqh"><Icon n="ship-wheel" size={20} />{kind === "month" ? T("Carry into next month") : T("Carry into next week")}</span>{msg && <span className="m" role="status">{msg}</span>}
      {points.map((t) => {
        const has = plan.some((p) => p.t === t);
        return (
          <div key={t} className="rvcarryrow">
            <p>{t}</p>
            <button type="button" className={has ? "ghost" : "primary"} disabled={busy || has || !row || plan.length >= PLAN_MAX} onClick={() => add(t)}>
              {has ? <><Icon n="check" size={15} tone={false} />{T("On today's course")}</> : <><Icon n="plus" size={15} tone={false} />{T("Add to today's course")}</>}
            </button>
          </div>
        );
      })}
      <a className="linkish" href="#journal/day">{T("Open today's course ›")}</a>
    </section>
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
      <div className="rvkey"><span><i className="pl" />{T("Trade with a take-profit or safety exit")}</span><span><i className="np" />{T("No take-profit or safety exit")}</span></div>
    </div>
  );
}
