import { flagOf, countryName } from "../../components/MemberCard.jsx";
import SplitPick, { splitTips } from "../../components/SplitPick.jsx";
import { MARKETS, marketLabel, marketOfKey, cfOf } from "../../lib/markets.js";
import React, { useEffect, useMemo, useRef, useState } from "react";
import { TwoStepSettings } from "../../components/TwoStep.jsx";
import Icon, { Lead, plain, Tile } from "../../components/Icon.jsx";
import About from "./About.jsx";
import { useDelayed, UndoButton } from "../../components/Confirm.jsx";
import { T, lang } from "../../lib/i18n.js";
import { applyTheme } from "../../lib/theme.js";
import { supabase, SUPABASE_URL } from "../../lib/supabase.js";
import * as acct from "../../lib/account.js";
import { universe, match, keyFor, watchlists, coinLabel } from "../../lib/assets.js";
import { call, whyFailed } from "../../lib/service.js";
import { assetHref } from "../../components/Search.jsx";
import Communities from "../../components/Communities.jsx";
import Push from "../../components/Push.jsx";
import Score from "../../components/Score.jsx";
import { useSwitch, linkProps } from "../../components/Switch.jsx";
import { ShareTrades } from "../../components/TradeShare.jsx";
import { SOUNDS, DEFAULTS as SOUND_DEFAULTS, play as playSound } from "../../lib/sound.js";
import Failed from "../../components/Failed.jsx";
import { rows } from "../../lib/store.js";

// ⚙️ Settings: one page, sections down the left, each choice saved the moment it changes. Everything is stored
// where the classic app keeps it, so both apps stay in step.
const SECTIONS = () => [
  ["account", T("Account"), "user"],
  ["display", T("Display & language"), "sun-moon"],
  ["markets", T("Markets & watchlists"), "chart-candlestick"],
  ["alerts", T("Alerts & email"), "bell"],
  ["logbook", T("Logbook & podcasts"), "notebook"],
  ["trading", T("Trading"), "ticket"],
  ["ai", T("AI"), "sparkles"],
  ["privacy", T("Chat & communities"), "users"],
  ["canvas", T("Canvas"), "sailboat"],
  ["ripples", T("Ripples"), "radio"],
  ["about", T("About & release notes"), "info"],
];

// what each section holds: the hover note, and on a phone a long press (21 Dec 2026)
const SECTION_TIP = () => ({ account: T("Your profile and card, your plan, sign-in, and inviting a friend."), display: T("Day or night, and the app's language."),
  markets: T("The markets you trade, and your watchlist for each one."), alerts: T("What MarketNavi tells you about and how: notifications, reading alerts, funnel and Radar alerts, emails, news and company alerts, and sounds."),
  logbook: T("The daily video and, on Pro, your Passage Plan, its voice and the podcast feeds."),
  trading: T("How the trade ticket's orders are looked after: the trailing safety exit and take profit 1."), ai: T("Your settings for the AI Navigator."),
  privacy: T("Communities, the crew, sharing your trades, private messages and blocked people."), canvas: T("Whether Canvas shows MarketNavi's starter Groups and example Sets."),
  ripples: T("How Ripples looks: the assets beside the pond, ripple strength and heat haze."), about: T("Which version you're on, and what changed lately.") });

export default function Settings({ account, section }) {
  const [prefs, setPrefs] = useState(null);
  const [alerts, setAlerts] = useState(undefined);
  const [saved, setSaved] = useState("");
  const timer = useRef(null);
  // Nothing can be changed until it has been read: a blank form saved over what was stored (1 Jan 2027).
  const [bad, setBad] = useState(null), [round, setRound] = useState(0);
  useEffect(() => { Promise.all([acct.preferences(), acct.alertPrefs()]).then(([p, a]) => { setPrefs(p); setAlerts(a); setBad(null); }).catch(async (e) => setBad(await whyFailed(e))); }, [round]);
  // the trade ticket is admins-only for now, so its settings are too
  const sections = SECTIONS().filter(([k]) => k !== "trading" || (account && account.admin));
  const on = sections.some((s) => s[0] === section) ? section : "account";
  const [shown, go, pending] = useSwitch(on);                  // ⚡ the section lights up at once
  const flash = (ok) => { setSaved(ok ? T("Saved") : T("That didn't save. Please try again.")); clearTimeout(timer.current); timer.current = setTimeout(() => setSaved(""), 2200); };
  const set = async (updates) => {
    const was = Object.fromEntries(Object.keys(updates).map((k) => [k, prefs.settings[k]]));
    setPrefs((p) => ({ ...p, settings: { ...p.settings, ...updates } }));
    try { await acct.saveSettings(updates, was); flash(true); window.dispatchEvent(new Event("mn-settings")); } catch (e) { setPrefs((p) => ({ ...p, settings: { ...p.settings, ...was } })); flash(false); }
  };
  const setAlert = async (updates) => {
    const was = Object.fromEntries(Object.keys(updates).map((k) => [k, (alerts || {})[k]]));
    setAlerts((a) => ({ ...(a || {}), ...updates }));
    try { await acct.saveAlertPrefs(updates); flash(true); } catch (e) { setAlerts((a) => ({ ...(a || {}), ...was })); flash(false); }
  };
  if (!prefs) return bad ? <div className="page"><h1>{T("Settings")}</h1><Failed what={T("Your settings couldn't be read.")} why={bad} again={() => { setBad(null); setRound((n) => n + 1); }} /></div> : <div className="empty">{T("Loading…")}</div>;
  const s = prefs.settings;
  const props = { s, set, alerts, setAlert, prefs, setPrefs, account, flash };
  return (
    <div className="settings">
      <nav className="snav" aria-label={T("Settings")}>
        <h1>{T("Settings")}</h1>
        {sections.map(([k, l, d]) => (
          <a key={k} {...linkProps(k, `settings/${k}`, go)} className={shown === k ? "on" : ""} aria-current={shown === k ? "page" : undefined} title={SECTION_TIP()[k]}>
            <Tile n={d} size={17} />{l}
          </a>
        ))}
      </nav>
      <div className={"sbody" + (pending ? " switching" : "")}>
        {on === "account" && <Account {...props} />}
        {on === "display" && <Display {...props} />}
        {on === "markets" && <Markets {...props} />}
        {on === "alerts" && <Alerts {...props} />}
        {on === "logbook" && <Logbook {...props} />}
        {on === "trading" && <Trading {...props} />}
        {on === "ai" && <AI {...props} />}
        {on === "privacy" && <Privacy {...props} />}
        {on === "canvas" && <LatticeSet {...props} />}
        {on === "ripples" && <RipplesSet {...props} />}
        {on === "about" && <About account={account} />}
      </div>
      <div className={"toast" + (saved ? " show" : "")} role="status" aria-live="polite">{saved}</div>
    </div>
  );
}

// ---- building blocks ---------------------------------------------------------------------------------------------

// sub: an option of the row above it (indented under it).
function Row({ title, help, children, wide, sub }) {
  return (
    <div className={"srow2" + (wide ? " wide" : "") + (sub ? " subopt" : "")}>
      <div className="stext"><div className="stitle">{title}</div>{help && <div className="shelp">{help}</div>}</div>
      <div className="sctl">{children}</div>
    </div>
  );
}
function Switch({ on, onChange, label }) {
  return <button type="button" role="switch" aria-checked={!!on} aria-label={label} className={"switch" + (on ? " on" : "")} onClick={() => onChange(!on)}><span /></button>;
}
function Seg({ value, options, onChange, label }) {
  return (
    <div className="seg" role="radiogroup" aria-label={label}>
      {options.map(([k, l]) => <button key={k} type="button" role="radio" aria-checked={value === k} className={value === k ? "on" : ""} onClick={() => onChange(k)}>{l}</button>)}
    </div>
  );
}
function Section({ title, sub, children }) {
  return <section className="sgroup"><h2>{title}</h2>{sub && <p className="sub">{sub}</p>}<div className="srows">{children}</div></section>;
}

// ---- Account -------------------------------------------------------------------------------------------------------

const PLAN_LABEL = () => ({ free: T("Free"), plus: "Plus", pro: "Pro", elite: "Elite" });

// Every country, named in the app's language, A to Z (9 Dec 2026: an optional flag on the member card).
const CC = "AD AE AF AG AI AL AM AO AR AS AT AU AW AX AZ BA BB BD BE BF BG BH BI BJ BL BM BN BO BQ BR BS BT BW BY BZ CA CC CD CF CG CH CI CK CL CM CN CO CR CU CV CW CX CY CZ DE DJ DK DM DO DZ EC EE EG EH ER ES ET FI FJ FK FM FO FR GA GB GD GE GF GG GH GI GL GM GN GP GQ GR GT GU GW GY HK HN HR HT HU ID IE IL IM IN IQ IR IS IT JE JM JO JP KE KG KH KI KM KN KP KR KW KY KZ LA LB LC LI LK LR LS LT LU LV LY MA MC MD ME MF MG MH MK ML MM MN MO MP MQ MR MS MT MU MV MW MX MY MZ NA NC NE NF NG NI NL NO NP NR NU NZ OM PA PE PF PG PH PK PL PM PN PR PS PT PW PY QA RE RO RS RU RW SA SB SC SD SE SG SH SI SK SL SM SN SO SR SS ST SV SX SY SZ TC TD TG TH TJ TK TL TM TN TO TR TT TV TW TZ UA UG US UY UZ VA VC VE VG VI VN VU WF WS XK YE YT ZA ZM ZW".split(" ");
let countries = null, countriesLang = "";
const COUNTRIES = () => {
  const lang = document.documentElement.lang || "en";
  if (!countries || countriesLang !== lang) { countriesLang = lang; countries = CC.map((cc) => [cc, countryName(cc)]).sort((a, b) => a[1].localeCompare(b[1], lang)); }
  return countries;
};

function Account({ s, set, account, flash }) {
  const [p, setP] = useState(null);
  const [name, setName] = useState(""), [bio, setBio] = useState(""), [country, setCountry] = useState("");
  const [busy, setBusy] = useState(false);
  const file = useRef(null);
  const [bad, setBad] = useState(null), [round, setRound] = useState(0);
  useEffect(() => { acct.profile().then((x) => { setP(x); setName(x.display_name || ""); setBio(x.bio || ""); setCountry(x.country || ""); setBad(null); }).catch(async (e) => setBad(await whyFailed(e))); }, [round]);
  // The country goes only once it exists (sql/2027-01-20_member_card.sql adds the column; before that a save without it still works).
  const save = async (e) => {
    e.preventDefault(); setBusy(true);
    try { await acct.saveProfile(p, { display_name: name.trim() || null, bio: bio.trim() || null, ...("country" in p || country ? { country: country || null } : {}) }); setP({ ...p, display_name: name.trim(), bio: bio.trim(), country }); flash(true); } catch (err) { flash(false); }
    setBusy(false);
  };
  const photo = async (f) => {
    if (!f) return; setBusy(true);
    try { const url = await acct.uploadAvatar(f); await acct.saveProfile(p, { avatar_url: url }); setP({ ...p, avatar_url: url }); flash(true); } catch (err) { flash(false); }
    setBusy(false);
  };
  return (
    <>
      <Section title={T("Your profile")} sub={T("How other members see you in comments and chat.")}>
        {p === null ? (bad ? <Failed what={T("Your profile couldn't be read.")} why={bad} again={() => { setBad(null); setRound((n) => n + 1); }} /> : <p className="sub">{T("Loading…")}</p>) : (
          <form className="profile" onSubmit={save}>
            <button type="button" className="avatar" onClick={() => file.current.click()} title={T("Change your photo")} aria-label={T("Change your photo")}>
              {p.avatar_url ? <img src={p.avatar_url} alt="" /> : <span>{(name || account.user.email || "?").slice(0, 1).toUpperCase()}</span>}
              <i>{T("Change")}</i>
            </button>
            <input ref={file} type="file" accept="image/png,image/jpeg,image/webp" hidden onChange={(e) => photo(e.target.files[0])} />
            <div className="form" style={{ flex: 1, minWidth: 220 }}>
              <div className="profscore"><Score n={p.social_score} /><span className="m">{T("Your social score: 5 points a comment, 1 a reply, 10 for each thumbs up from someone else, and 100 for each friend you invite who joins.")}</span></div>
              <label>{T("Display name")}<input type="text" maxLength={40} value={name} onChange={(e) => setName(e.target.value)} /></label>
              <label>{T("Short bio")}<textarea rows={2} maxLength={160} value={bio} onChange={(e) => setBio(e.target.value)} /></label>
              <label>{T("Country (optional)")}
                <select value={country} onChange={(e) => setCountry(e.target.value)}>
                  <option value="">{T("Not shown")}</option>
                  {COUNTRIES().map(([cc, n]) => <option key={cc} value={cc}>{flagOf(cc)} {n}</option>)}
                </select>
              </label>
              <div><button type="submit" className="primary" disabled={busy}>{T("Save profile")}</button></div>
            </div>
          </form>
        )}
      </Section>
      {/* 🪪 What other members see on your card when they tap your photo (9 Dec 2026). */}
      <Section title={T("Your profile card")} sub={T("Members see your card when they tap your photo in Social: your name, photo, bio, member since, social score and counts. Choose what else it shows.")}>
        <Row title={T("Show my country")} help={T("As a flag beside your name, if you chose a country above.")}><Switch label={T("Show my country")} on={s.card_country !== false} onChange={(v) => set({ card_country: v })} /></Row>
        <Row title={T("Show what I trade")} help={T("Crypto, equities or both, from Markets & watchlists › Markets you trade.")}><Switch label={T("Show what I trade")} on={s.card_markets !== false} onChange={(v) => set({ card_markets: v })} /></Row>
        <Row title={T("Show my recent posts")} help={T("Your last three public messages and comments. Private and community messages never show.")}><Switch label={T("Show my recent posts")} on={s.card_recent !== false} onChange={(v) => set({ card_recent: v })} /></Row>
      </Section>
      <Section title={T("Plan")}>
        <Row title={T("Account level: {plan}", { plan: PLAN_LABEL()[account.plan] || account.plan })} help={T("Free during the beta.")}>
          <a className="ghost" href="https://marketnavi.ai/pricing.html" target="_blank" rel="noopener noreferrer">{account.plan === "elite" ? T("Compare plans") : T("Upgrade")}</a>
        </Row>
        <Row title={T("Features not in my plan")} help={T("Hide keeps the screens simple: you only see what your plan includes. Grey out shows everything, with what your plan doesn't include greyed.")}>
          <Seg label={T("Features not in my plan")} value={s.plan_display === "grey" ? "grey" : "hide"} options={[["hide", T("Hide")], ["grey", T("Grey out")]]} onChange={(v) => set({ plan_display: v })} />
        </Row>
      </Section>
      <InviteFriend account={account} />
      <Section title={T("Sign-in")}>
        <Row title={account.user.email} help={T("The email you sign in with.")}>
          <button type="button" className="ghost" onClick={() => supabase.auth.signOut()}>{T("Log out")}</button>
        </Row>
        <TwoStepSettings flash={flash} />
      </Section>
    </>
  );
}

// 👋 Invite a friend, as the classic app: the invite is saved here and the worker emails it within five minutes. The
// inviter gets 100 social points when they join (claim_invite_points, when the new account first signs in).
const cleanEmail = (v) => { const t = String(v || "").trim().toLowerCase(); return /^[^@\s]+@[^@\s]+\.[^@\s.]+$/.test(t) ? t : ""; };
function InviteFriend({ account }) {
  const [email, setEmail] = useState("");
  const [msg, setMsg] = useState(null);
  const [busy, setBusy] = useState(false);
  const [list, setList] = useState(null);
  const [bad, setBad] = useState(null);
  const load = () => rows(supabase.from("invites").select("email, created_at, credited_at").order("created_at", { ascending: false }).limit(500))
    .then((l) => { setList(l); setBad(null); }, async (e) => setBad(await whyFailed(e)));
  useEffect(() => { load(); }, []);
  const send = async (e) => {
    e.preventDefault();
    const to = cleanEmail(email);
    if (!to) { setMsg(["bad", T("Enter a valid email address.")]); return; }
    if (to === String(account.user.email || "").toLowerCase()) { setMsg(["bad", T("Use someone else's email address.")]); return; }
    setBusy(true);
    const { error } = await supabase.from("invites").insert({ inviter_id: account.user.id, email: to });
    let m = ["ok", T("Invite sent.")];
    if (error) {
      const text = String(error.message || "").toLowerCase();
      if (error.code === "23505" || text.includes("duplicate")) {
        const { data } = await supabase.rpc("invite_again", { address: to });
        const c = String(data || "").replace(/"/g, "");
        m = c === "ok" ? ["ok", T("That invite was already saved. The email was sent again.")]
          : c === "recent" ? ["bad", T("They were emailed in the last day. Try again tomorrow.")]
          : c === "joined" ? ["ok", T("They have already joined.")] : ["bad", T("That invite couldn't be saved. Please try again.")];
      } else if (text.includes("invite limit")) m = ["bad", T("The day's invites are used. Try again tomorrow.")];
      else if (text.includes("someone else")) m = ["bad", T("Use someone else's email address.")];
      else m = ["bad", T("That invite couldn't be saved. Please try again.")];
    }
    setBusy(false); setMsg(m);
    if (m[0] === "ok") setEmail("");
    load();
  };
  const joined = (list || []).filter((r) => r.credited_at).length;
  return (
    <Section title={T("Invite a friend")} sub={T("Know an experienced trader who would suit the beta? We will email them. Seats are approved by our team, and you get 100 social points once they join.")}>
      <form className="invform" onSubmit={send}>
        <input type="email" value={email} onChange={(e) => { setEmail(e.target.value); setMsg(null); }} placeholder={T("name@example.com")} aria-label={T("Their email")} autoComplete="off" />
        <button type="submit" className="primary" disabled={busy || !email.trim()}><Icon n="send" size={15} /> {T("Send invite")}</button>
      </form>
      {msg && <p className={"note " + (msg[0] === "ok" ? "good" : "bad")}>{msg[1]}</p>}
      {list && list.length > 0 && (
        <div className="invlist">
          <div className="m">{T("Invited {n} · joined {j}", { n: list.length, j: joined })}</div>
          <ul>
            {list.map((r) => {
              const done = !!r.credited_at, when = String((done ? r.credited_at : r.created_at) || "").slice(0, 10);
              return <li key={r.email} title={done ? T("Joined on {date}", { date: when }) : T("Invited on {date}, not joined yet", { date: when })}>
                <Icon n={done ? "circle-check" : "hourglass"} size={15} tone={done ? "green" : false} /><span>{r.email}</span></li>;
            })}
          </ul>
        </div>
      )}
    </Section>
  );
}

// ---- Display & language ----------------------------------------------------------------------------------------------

function Display({ s, set }) {
  const [m, setM] = useState(null);
  useEffect(() => { acct.meta().then(setM); }, []);
  const mode = s.ui_mode || "auto";
  return (
    <>
      <Section title={T("Appearance")}>
        <Row title={T("Day or night")} help={T("Auto follows your device.")}>
          <Seg label={T("Day or night")} value={mode} options={[["day", <><Icon n="sun" size={16} /> {T("Day")}</>], ["night", <><Icon n="moon" size={16} /> {T("Night")}</>], ["auto", <><Icon n="sun-moon" size={16} /> {T("Auto")}</>]]}
            onChange={(v) => { applyTheme({ ...s, ui_mode: v }); set({ ui_mode: v }); }} />
        </Row>
      </Section>
      <Section title={T("Language")} sub={T("The app follows your browser's language until you pick one here.")}>
        <div className="langs">
          {(m ? m.languages : []).map((l) => (
            <button key={l.code} type="button" className={"lang" + (lang === l.code ? " on" : "")} aria-pressed={lang === l.code}
              onClick={async () => { await set({ language: l.code }); window.location.reload(); }}>
              <img src={`${import.meta.env.BASE_URL}flags/${l.flag}.svg`} alt="" width="28" height="21" />
              <span><b>{l.name}</b><span className="m">{l.english}</span></span>
            </button>
          ))}
        </div>
      </Section>
    </>
  );
}

// ---- Markets & watchlists ---------------------------------------------------------------------------------------------

// 🛢️💱 Four markets (9 Dec 2026): each one on or off. At least one stays on. Commodities and Forex live in the equity
// watchlist (they are priced like equities), so their lists here are that watchlist's entries for their market.
const MARKET_KEYS = { crypto: "trade_crypto", equity: "trade_equities", commodity: "trade_commodities", forex: "trade_forex" };
function Markets({ s, set, prefs, setPrefs, flash }) {
  const on = (m) => s[MARKET_KEYS[m]] !== false;
  const count = MARKETS.filter(on).length;
  const helps = { crypto: T("Coins, from Binance and CoinGecko."), equity: T("US shares, from Yahoo."),
    commodity: T("Metals, energy, grains and softs: 16 futures markets."), forex: T("Currency pairs and the US dollar index: 16 markets.") };
  const only = (m) => Object.fromEntries(Object.entries(prefs.equity || {}).filter(([id]) => marketOfKey(keyFor("equity", id)) === m));
  const setOnly = (m) => (l) => setPrefs((p) => ({ ...p, equity: { ...Object.fromEntries(Object.entries(p.equity || {}).filter(([id]) => marketOfKey(keyFor("equity", id)) !== m)), ...l } }));
  return (
    <>
      <Section title={T("Markets you trade")} sub={T("Which markets the app shows: tables, alerts and the daily summary.")}>
        {MARKETS.map((m) => (
          <Row key={m} title={marketLabel(m)} help={helps[m]}>
            <Switch label={marketLabel(m)} on={on(m)} onChange={(v) => { if (v || count > 1) set({ [MARKET_KEYS[m]]: v }); }} />
          </Row>
        ))}
      </Section>
      <Watchlist kind="crypto" title={T("Crypto watchlist")} list={prefs.crypto} setList={(l) => setPrefs((p) => ({ ...p, crypto: l }))} flash={flash} />
      <Watchlist kind="equity" market="equity" title={T("Equity watchlist")} list={only("equity")} setList={setOnly("equity")} flash={flash} />
      <Watchlist kind="equity" market="commodity" title={T("Commodities watchlist")} list={only("commodity")} setList={setOnly("commodity")} flash={flash} />
      <Watchlist kind="equity" market="forex" title={T("Forex watchlist")} list={only("forex")} setList={setOnly("forex")} flash={flash} />
    </>
  );
}

function Watchlist({ kind, market, title, list, setList, flash }) {
  const later = useDelayed();
  const latest = useRef(list);
  latest.current = list;
  const [all, setAll] = useState([]);
  const [q, setQ] = useState("");
  useEffect(() => { universe().then((u) => setAll(u.filter((a) => a.kind === (market || kind)))).catch(() => {}); }, [kind, market]);
  const ids = Object.keys(list || {});
  const hits = useMemo(() => match(all, q, new Set(), 6).filter((a) => !ids.includes(a.id)), [all, q, ids.join(",")]);
  // Each add or remove is saved on its own (acct.watchSet), so it never undoes an asset added meanwhile elsewhere.
  const save = async (id, name) => { try { await acct.watchSet(kind, id, name); watchlists.reset(); flash(true); } catch (e) { flash(false); throw e; } };
  const change = (next, id, name) => { const was = latest.current; setList(next); save(id, name).catch(() => setList(was)); };
  const label = (id) => { const c = cfOf(id); if (c) return c.name; const v = list[id]; return typeof v === "string" ? v : id; };
  return (
    <Section title={title} sub={T("The app's tables, alerts and daily summary follow these.")}>
      <div className="wl">
        {ids.map((id) => (
          <span key={id} className="wlitem">
            <a href={assetHref(keyFor(kind, id))} className={later.held(id) ? "gone" : ""}>{label(id)}</a>
            {later.held(id) ? <UndoButton onUndo={() => later.undo(id)} />
              : <button type="button" aria-label={T("Remove from your watchlist")} title={T("Remove from your watchlist")}
                onClick={() => { const nm = list[id]; later.run(id, () => save(id, null), () => save(id, nm), () => { const n = { ...latest.current }; delete n[id]; setList(n); }); }}><Icon n="x" size={14} /></button>}
          </span>
        ))}
        {!ids.length && <span className="m">{T("Nothing here yet.")}</span>}
      </div>
      <div className="wladd">
        <input type="search" value={q} onChange={(e) => setQ(e.target.value)} placeholder={kind === "crypto" ? T("Add a coin, e.g. Solana") : market === "commodity" ? T("Add a commodity, e.g. Gold") : market === "forex" ? T("Add a currency pair, e.g. EUR/USD") : T("Add a company, e.g. Microsoft")} aria-label={T("Add to watchlist")} />
        {q.trim() && (
          <div className="wlhits">
            {hits.map((a) => <button key={a.id} type="button" onClick={() => { const nm = kind === "crypto" ? coinLabel(a.name, a.symbol) : a.name; change({ ...list, [a.id]: nm }, a.id, nm); setQ(""); }}><b>{a.symbol}</b> <span className="m">{a.name}</span> <span className="add">+ {T("Add")}</span></button>)}
            {!hits.length && <span className="m" style={{ padding: "8px 12px" }}>{T("No match.")}</span>}
          </div>
        )}
      </div>
    </Section>
  );
}

// ---- Alerts & email ------------------------------------------------------------------------------------------------

const CROSS_ROWS = [["p50", "+50"], ["p20", "+20"], ["m20", "−20"], ["m50", "−50"]];
const CROSS_WORDS = () => ({
  up_p50: T("gets strongly bullish"), dn_p50: T("fades back from strongly bullish"), up_p20: T("turns bullish (leaves neutral)"),
  dn_p20: T("falls back into neutral"), up_m20: T("rises back into neutral"), dn_m20: T("turns bearish (leaves neutral)"),
  up_m50: T("fades back from strongly bearish"), dn_m50: T("gets strongly bearish"), flip_up: T("flips from bearish to bullish"), flip_dn: T("flips from bullish to bearish"),
});
const DEFAULTS = { trend: ["up_p20", "dn_m20", "up_p50", "dn_m50", "flip_up", "flip_dn"], stretch: ["up_p50", "dn_m50", "dn_p50", "up_m50"], flow: ["up_p20", "dn_m20", "flip_up", "flip_dn"],
  market: ["up_p50", "dn_m50", "flip_up", "flip_dn"] };
// Market sentiment is coloured by its own steps everywhere (+40 / +6 / −6 / −40, score_colours.py), so its borders are those.
const MARKET_ROWS = [["p50", "+40"], ["p20", "+6"], ["m20", "−6"], ["m50", "−40"]];

// Market sentiment's ticks before any are saved: the old single ± line's nearest borders (alerts.reading_crossings).
const marketStart = (a) => {
  if (a.market_high_alert == null || a.market_high_alert === "") return DEFAULTS.market;
  return Math.abs(Number(a.market_high_alert) - 50) * 2 < 23 ? ["up_p20", "dn_m20"] : ["up_p50", "dn_m50"];
};

function Borders({ reading, s, set, start, rows }) {
  const ticked = Array.isArray(s[`${reading}_crossings`]) ? s[`${reading}_crossings`] : (start || DEFAULTS[reading]);
  const w = CROSS_WORDS();
  const flip = (k) => set({ [`${reading}_crossings`]: ticked.includes(k) ? ticked.filter((x) => x !== k) : [...ticked, k] });
  const chip = (k, arrow) => <button key={k} type="button" className={"xchip" + (ticked.includes(k) ? " on" : "")} aria-pressed={ticked.includes(k)} onClick={() => flip(k)}>{arrow} {w[k]}</button>;
  return (
    <div className="borders">
      {(rows || CROSS_ROWS).map(([code, v]) => (
        <div key={code} className="brow"><span className="bval">{v}</span>{chip(`up_${code}`, "▲")}{chip(`dn_${code}`, "▼")}</div>
      ))}
      <div className="brow"><span className="bval">⇅</span>{chip("flip_up", "⇧")}{chip("flip_dn", "⇩")}</div>
      {!ticked.length && <p className="sub">{T("Nothing ticked: no alerts for this reading.")}</p>}
    </div>
  );
}

function Alerts({ s, set, alerts, setAlert, account }) {
  const [m, setM] = useState(null);
  useEffect(() => { acct.meta().then(setM); }, []);
  if (alerts === undefined) return <p className="sub">{T("Loading…")}</p>;
  const a = alerts || {};
  const trendOn = a.enabled !== false, stretchOn = !!s.stretch_alert_on, flowOn = !!s.flow_alert_on;
  const marketOn = !!a.market_alerts_enabled;
  const zone = a.digest_tz || Intl.DateTimeFormat().resolvedOptions().timeZone;
  const zones = m ? (m.zones.includes(zone) ? m.zones : [zone, ...m.zones]) : [zone];
  const brief = s.briefing && typeof s.briefing === "object" ? s.briefing : {};
  const pro = ["pro", "elite"].includes(account.plan);
  return (
    <>
      <Section title={T("Notifications on this device")} sub={T("Your alerts as phone or computer notifications, as well as under the bell. Turn them on for each device you use.")}>
        <Push />
      </Section>
      <Section title={T("Reading alerts")} sub={T("An alert when a reading of an asset on your watchlists, or a market's sentiment, crosses a colour border you tick, once the new colour holds.")}>
        <Row title={<><Icon n="trending-up" size={16} /> {T("Trend alerts")}</>} wide={trendOn}>
          <Switch label={T("Trend alerts")} on={trendOn} onChange={(v) => setAlert({ enabled: v })} />
        </Row>
        {trendOn && <Borders reading="trend" s={s} set={set} />}
        <Row title={<><Icon n="target" size={16} /> {T("Stretch alerts")}</>} help={T("Off unless you switch it on. When switched on, the current colours are noted quietly; only new crossings alert.")}>
          <Switch label={T("Stretch alerts")} on={stretchOn} onChange={(v) => set({ stretch_alert_on: v })} />
        </Row>
        {stretchOn && <Borders reading="stretch" s={s} set={set} />}
        <Row title={<><Icon n="audio-lines" size={16} /> {T("Flow alerts")}</>}>
          <Switch label={T("Flow alerts")} on={flowOn} onChange={(v) => set({ flow_alert_on: v })} />
        </Row>
        {flowOn && <Borders reading="flow" s={s} set={set} />}
        {"market_alerts_enabled" in a && (
          <Row title={<><Icon n="globe" size={16} /> {T("Market sentiment alerts")}</>} help={T("Crypto and stock market sentiment, for each market you trade (Settings › Markets you trade). It updates about every 12 hours (and straight away when big news breaks), and a new colour counts once it holds at the next update.")}>
            <Switch label={T("Market sentiment alerts")} on={marketOn} onChange={(v) => setAlert({ market_alerts_enabled: v })} />
          </Row>
        )}
        {marketOn && <Borders reading="market" s={s} set={set} start={marketStart(a)} rows={MARKET_ROWS} />}
      </Section>
      <NewsAlerts s={s} set={set} />
      <CompanyAlerts s={s} set={set} />
      <Sounds s={s} set={set} />
      {/* 🔔 One place for how funnels and Radar scans alert (10 Dec 2026); each funnel and scan has just its bell */}
      <Section title={T("Funnels and Radar scans")} sub={T("Each funnel and scan switches its own alerts on or off with its bell. These settings apply to all of them.")}>
        <Row title={<><Icon n="funnel" size={16} /> {T("Funnel alerts")}</>} help={T("A note when assets newly become Candidates in one of your funnels.")}>
          <Switch label={T("Funnel alerts")} on={s.funnel_alerts !== false} onChange={(v) => set({ funnel_alerts: v })} />
        </Row>
        <Row title={<><Icon n="send" size={16} /> {T("How alerts arrive")}</>} help={T("For every Radar scan whose bell is on. Funnel alerts arrive in the app.")}>
          <Seg label={T("How alerts arrive")} value={["digest", "app"].includes(s.canvas_alert_channel) ? s.canvas_alert_channel : "instant"}
            options={[["instant", T("Instant")], ["digest", T("Daily digest")], ["app", T("App only")]]} onChange={(v) => set({ canvas_alert_channel: v })} />
        </Row>
        <Row title={<><Icon n="sparkles" size={16} /> {T("A new funnel or scan's first run")}</>} help={T("Its first answers are mostly old news, so by default they are noted quietly.")}>
          <Seg label={T("A new funnel or scan's first run")} value={s.canvas_first_alerts ? "alert" : "quiet"}
            options={[["quiet", T("Don't alert")], ["alert", T("Alert")]]} onChange={(v) => set({ canvas_first_alerts: v === "alert" })} />
        </Row>
      </Section>
      <Section title={T("Emails")}>
        <Row title={<><Icon n="zap" size={16} /> {T("Instant alerts")}</>} help={T("One email as soon as a reading or a market's sentiment crosses a border you ticked.")}>
          <Switch label={T("Instant alerts")} on={a.instant_email !== false} onChange={(v) => setAlert({ instant_email: v })} />
        </Row>
        <Row title={<><Icon n="mail" size={16} /> {T("Daily alerts summary")}</>} help={T("One email a day with everything that crossed a border you ticked.")}>
          <Switch label={T("Daily alerts summary")} on={!!a.digest_enabled} onChange={(v) => setAlert(v && !a.digest_enabled ? { digest_enabled: true, last_digest_at: new Date().toISOString(), digest_tz: zone, digest_hour: a.digest_hour ?? 8 } : { digest_enabled: v })} />
        </Row>
        {a.digest_enabled && (
          <>
            <Row sub title={<><Icon n="clipboard-list" size={16} /> {T("Include watchlist summary")}</>}><Switch label={T("Include watchlist summary")} on={a.digest_watchlist !== false} onChange={(v) => setAlert({ digest_watchlist: v })} /></Row>
            <Row sub title={<><Icon n="funnel" size={16} /> {T("Include funnels summary")}</>}><Switch label={T("Include funnels summary")} on={s.digest_funnels !== false} onChange={(v) => set({ digest_funnels: v })} /></Row>
          </>
        )}
        <Row title={T("Your morning time")} help={T("Your daily summary email is sent at this time, and your Passage Plan is ready an hour before it.")}>
          <select value={a.digest_hour ?? 8} onChange={(e) => setAlert({ digest_hour: +e.target.value, digest_tz: zone })} aria-label={T("Your morning time")}>
            {Array.from({ length: 24 }, (_, h) => <option key={h} value={h}>{String(h).padStart(2, "0")}:00</option>)}
          </select>
          <select value={zone} onChange={(e) => setAlert({ digest_tz: e.target.value })} aria-label={T("Time zone")}>
            {zones.map((z) => <option key={z} value={z}>{z.replace(/_/g, " ")}</option>)}
          </select>
        </Row>
        {a.instant_email === false && !a.digest_enabled && <p className="sub">{T("Both are off, so alerts only appear in the app.")}</p>}
      </Section>
    </>
  );
}

// ---- 📓 Logbook & podcasts: the daily video, your Passage Plan, and the podcast feeds ------------------------------

// 🎯 Trading (Angus, 23 Dec 2026; trader and compliance reviews). One setting each, for every plan the ticket sends.
// Moving the safety exit by itself is for the eToro demo only: with real money that would be managing money, which
// needs a lawyer's sign-off first.
// a title whose fuller explanation shows on hover and on a tap
function Tap({ tip, children }) {
  const [open, setOpen] = useState(false);
  return <><button type="button" className="linkish taptitle" title={tip} aria-expanded={open} onClick={() => setOpen(!open)}>{children}</button>{open && <span className="shelp">{tip}</span>}</>;
}

function Trading({ s, set }) {
  const split = s.tp1_split === "all" || s.tp1_split === "none" ? s.tp1_split : "third";
  return (
    <><Section title={<><Icon n="bot" /> {T("George")}</>}><Row title={T("George's settings")} help={T("Risk appetite, trading styles, markets, platforms, ladders and exits. They open on his own page, beside the ideas they change.")}>
      <a className="ghost bordered" href="#trade" onClick={() => set({ trade_mode: "autopilot", george_open: { ...(s.george_open || {}), settings: true } })}>{T("Open")}</a></Row></Section>
    <Section title={<><Icon n="ticket" /> {T("Trade ticket")}</>}>
      <Row title={<Tap tip={T("Flotilla plans on the eToro demo, never Bareboat: after each daily close (weekly for long-term plans), MarketNavi moves the safety exit closer behind the best close so far, never further away (swing trades from take profit 1), and closes the position if a close is already past it and eToro's own price agrees. You get a note each time. A safety exit isn't guaranteed: prices can jump past it. With real money you move it yourself for now.")}><Icon n="shield" size={16} /> {T("Move my safety exit automatically")}</Tap>}
        help={T("eToro demo: MarketNavi moves it closer after each close, never further away, and closes the position if a close is past it. Tap the title for more.")}>
        <Switch label={T("Move my safety exit automatically")} on={s.auto_trail !== false} onChange={(v) => set({ auto_trail: v })} />
      </Row>
      <Row wide title={<><Icon n="target" size={16} /> {T("At take profit 1")}</>}
        help={T("For swing trades the trail starts at take profit 1 and never goes below your average entry plus costs.")}>
        <div className="splitpick">
          <SplitPick label={T("At take profit 1")} value={split} onChange={(v) => set({ tp1_split: v })} />
          {/* the choice explained under the pictures, in a fixed space, so nothing moves (UI review) */}
          <p className="shelp splitwhy">{splitTips()[split]}</p>
        </div>
      </Row>
    </Section></>
  );
}

function Logbook({ s, set, account }) {
  const [m, setM] = useState(null);
  useEffect(() => { acct.meta().then(setM); }, []);
  const brief = s.briefing && typeof s.briefing === "object" ? s.briefing : {};
  const pro = ["pro", "elite"].includes(account.plan);
  return (
    <>
      <Section title={<><Icon n="clapperboard" /> {T("Daily video")}</>}>
        <Row title={T("🎬 Play the daily video when I open the app")} help={T("Once a day, the first time you open the app after the new video is out. You can always watch it in 📸 Snapshot or the 📓 Logbook.")}>
          <Switch label={T("Daily video")} on={s.daily_video_auto !== false} onChange={(v) => set({ daily_video_auto: v })} />
        </Row>
      </Section>
      <Section title={<><Icon n="compass" /> {T("Your Passage Plan")}</>} sub={pro ? T("Ready each day an hour before your morning time, which you set in Alerts & email.") : T("Written and spoken for your own watchlist and funnels each morning. Comes with Pro.")}>
        {pro && (
          <>
            <Row title={T("Include my Journal: Your waypoints")} help={T("Yesterday's closed trades, open positions near their plan's limits, and a reminder to chart today's course and check in. Money results appear only in the written plan, never in the spoken one.")}>
              <Switch label={T("Include my Journal: Your waypoints")} on={brief.journal !== false} onChange={(v) => set({ briefing: { ...brief, journal: v } })} />
            </Row>
            <Row title={T("Email me when my Passage Plan is ready")} help={T("The daily summary email links it anyway.")}>
              <Switch label={T("Email me when my Passage Plan is ready")} on={!!brief.email} onChange={(v) => set({ briefing: { ...brief, email: v } })} />
            </Row>
            {m && Object.keys(m.voices).length > 0 && (
              <Row title={<><Icon n="audio-lines" size={16} /> {T("Passage Plan voice")}</>}>
                <select value={brief.voice || Object.keys(m.voices)[0]} onChange={(e) => set({ briefing: { ...brief, voice: e.target.value } })} aria-label={T("Passage Plan voice")}>
                  {Object.entries(m.voices).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
                </select>
              </Row>
            )}
            <Row title={T("Your morning time")}><a className="linkish" href="#settings/alerts">{T("Alerts & email")} ›</a></Row>
          </>
        )}
      </Section>
      {pro && <Feeds brief={brief} set={set} />}
    </>
  );
}

function Feeds({ brief, set }) {
  const [copied, setCopied] = useState("");
  const token = brief.token || "";
  const url = (path) => `${SUPABASE_URL.replace(/\/$/, "")}/storage/v1/object/public/briefings/${path}`;
  const copy = (u) => { navigator.clipboard.writeText(u).then(() => { setCopied(u); setTimeout(() => setCopied(""), 1800); }).catch(() => {}); };
  const renew = () => {
    const bytes = crypto.getRandomValues(new Uint8Array(18));
    const fresh = btoa(String.fromCharCode(...bytes)).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
    set({ briefing: { ...brief, token: fresh } });
  };
  const rows = [[<><Icon n="compass" size={16} /> {T("Your Passage Plan")}</>, "p", token ? url(`${token}/feed.xml`) : ""], [<><Icon n="globe" size={16} /> {T("Morning Outlook")}</>, "o", url("general/feed.xml")]];
  return (
    <Section title={<><Icon n="mic" /> {T("Listen in a podcast app")}</>} sub={T("Add these feeds to Apple Podcasts (Library, then Follow a Show by URL), Pocket Casts or Overcast, and each one downloads by itself. Your own feed is private: anyone with the link can listen, so keep it to yourself. Spotify can't take private feeds.")}>
      {rows.map(([name, key, u]) => u && (
        <Row key={key} title={name} help={<span className="feedurl">{u}</span>}>
          <button type="button" className="ghost" onClick={() => copy(u)}>{copied === u ? <><Icon n="check" size={16} /> {T("Copied")}</> : <><Icon n="copy" size={16} /> {T("Copy link")}</>}</button>
        </Row>
      ))}
      <Row title={<><Icon n="refresh-cw" size={16} /> {T("Make a new private link")}</>} help={T("The old link stops getting new plans.")}>
        <button type="button" className="ghost bordered" onClick={renew} title={T("Make a new private link")} aria-label={T("Make a new private link")}><Icon n="refresh-cw" /></button>
      </Row>
    </Section>
  );
}

// ---- AI ---------------------------------------------------------------------------------------------------------------

function AI({ s, set }) {
  const [got, setGot] = useState(null), [round, setRound] = useState(0);
  useEffect(() => { call("/ai").then(setGot).catch(async (e) => setGot({ providers: [], default: "claude", down: await whyFailed(e) })); }, [round]);
  const chosen = s.ai_navigator || (got && got.default);
  return (
    <Section title={T("AI Navigator")} sub={T("Which AI answers your questions in the Navigator. News summaries and sentiment scores use one AI for everyone, chosen by MarketNavi.")}>
      {!got ? <p className="sub">{T("Loading…")}</p> : got.down ? <Failed what={T("The AI choices couldn't be read.")} why={got.down} again={() => { setGot(null); setRound((n) => n + 1); }} /> : (
        <Row title={T("Your Navigator AI")}>
          <Seg label={T("Your Navigator AI")} value={chosen} options={got.providers.map((p) => [p.id, p.label])} onChange={(v) => set({ ai_navigator: v })} />
        </Row>
      )}
    </Section>
  );
}

// ---- Chat & privacy -------------------------------------------------------------------------------------------------

function Privacy({ s, set }) {
  const blocked = Array.isArray(s.blocked) ? s.blocked : [];
  const names = s.blocked_names && typeof s.blocked_names === "object" ? s.blocked_names : {};
  return (
    <>
      <Section title={T("Communities")} sub={T("A community is a small private circle in the chat: its members can post to each other. Invite people with the add-person icon beside their name in the chat or comments.")}>
        <Communities />
      </Section>
      <Section title={T("The crew")} sub={T("The Captain and his crew post now and then in Comments and Chat: a point from the app's readings with a little humour, written by AI. Not advice.")}>
        <Row title={T("Show the crew's posts")}>
          <Switch label={T("Show the crew's posts")} on={!s.hide_crew} onChange={(v) => set({ hide_crew: !v })} />
        </Row>
      </Section>
      <ShareTrades s={s} set={set} />
      <Section title={T("Private messages")}>
        <Row title={T("Who can message me privately")} help={T("In the chat, a message to one person is private between the two of you.")}>
          <Seg label={T("Who can message me privately")} value={s.dm_from || "everyone"} options={[["everyone", T("Everyone")], ["favourites", T("Only my ⭐ favourites")], ["nobody", T("No one")]]} onChange={(v) => set({ dm_from: v })} />
        </Row>
      </Section>
      <Section title={T("Blocked people")} sub={T("You don't see their chat messages, and neither of you can message the other privately.")}>
        {!blocked.length ? <p className="sub">{T("No one blocked. Press the block icon beside a name in the chat to block someone.")}</p> : blocked.map((id) => (
          <Row key={id} title={names[id] || T("Member")}>
            <button type="button" className="ghost" onClick={() => { const n = { ...names }; delete n[id]; set({ blocked: blocked.filter((b) => b !== id), blocked_names: n }); }}>{T("Unblock")}</button>
          </Row>
        ))}
      </Section>
    </>
  );
}

// ---- Lattice -----------------------------------------------------------------------------------------------------------

function LatticeSet({ s, set }) {
  return (
    <Section title={T("Canvas")}>
      <Row title={T("Show provided starters and examples")} help={T("What MarketNavi provides (the starter Groups, the example Sets and the built-in alerts) sits in a folded “Provided by MarketNavi” section. Switch off to keep only your own. Hiding never changes anything.")}>
        <Switch label={T("Show provided starters and examples")} on={s.show_provided !== false} onChange={(v) => set({ show_provided: v })} />
      </Row>
    </Section>
  );
}

// ---- Ripples ------------------------------------------------------------------------------------------------------

// 🌊 How the Ripples page looks (read when the page opens; the Heat button on the page still turns the haze on and off)
function RipplesSet({ s, set }) {
  return (
    <Section title={T("Ripples")}>
      <Row title={T("Your positions and watchlist beside the pond")}
        help={T("Fixed: the ones in the news go to the top when the page opens and then stay put. Follow the news: they reorder as you move through time.")}>
        <Seg label={T("Your positions and watchlist beside the pond")} value={s.ripples_you === "live" ? "live" : "fixed"}
          options={[["fixed", T("Fixed")], ["live", T("Follow the news")]]} onChange={(v) => set({ ripples_you: v })} />
      </Row>
      <Row title={T("Hide quiet assets")} help={T("Leave out the positions and watchlist items beside the pond that have no news in view.")}>
        <Switch on={!!s.ripples_hide_quiet} onChange={(v) => set({ ripples_hide_quiet: v })} label={T("Hide quiet assets")} />
      </Row>
      <Row title={T("Ripple strength")} help={T("How bold the rings are when a story lands or you tap one.")}>
        <Seg label={T("Ripple strength")} value={s.ripples_ring || "normal"} options={[["subtle", T("Subtle")], ["normal", T("Normal")], ["bold", T("Bold")]]}
          onChange={(v) => set({ ripples_ring: v })} />
      </Row>
      <Row title={T("Heat haze")} help={T("How far the glow spreads around busy stories. The Heat button on the page still turns it on and off.")}>
        <Seg label={T("Heat haze")} value={s.ripples_haze || "medium"} options={[["small", T("Small")], ["medium", T("Medium")], ["wide", T("Wide")]]}
          onChange={(v) => set({ ripples_haze: v })} />
      </Row>
    </Section>
  );
}

// ---- News alerts and sounds (news_alerts.py, lib/sound.js) ----------------------------------------------------------

const NEWS_KINDS = () => [
  ["mine", "newspaper", T("Your assets in the news"), T("A new story two or more outlets carry names one of your positions or watchlist assets (at most once every 6 hours for each asset).")],
  ["spike", "flame", T("Coverage spike"), T("One of your assets gets several times its usual news in two hours.")],
  ["tone", "activity", T("Tone turning"), T("The news on one of your assets turns clearly upbeat or downbeat.")],
  ["big", "megaphone", T("Big stories"), T("A story six or more outlets pick up within hours, whatever it names.")],
  ["topic", "layers", T("Topic exposure"), T("One topic in the day's news is tied to a quarter or more of your open money.")],
  ["quiet", "circle-question-mark", T("Moved with no news"), T("One of your positions moved hard on its last daily close and nothing in the news names it.")],
  ["search", "search", T("Your saved searches"), T("A new story matches a Ripples search you chose to be alerted on.")],
];

function NewsAlerts({ s, set }) {
  const on = s.news_alerts && typeof s.news_alerts === "object" ? s.news_alerts : {};
  const searches = Array.isArray(s.ripple_alerts) ? s.ripple_alerts : [];
  const mins = s.ripple_alert_min && typeof s.ripple_alert_min === "object" ? s.ripple_alert_min : {};
  return (
    <Section title={T("News alerts (Ripples)")} sub={T("From the news in Ripples, for your positions and watchlist. At most 4 an hour; any more come together in one note.")}>
      {NEWS_KINDS().map(([k, ic, title, help]) => (
        <React.Fragment key={k}>
          <Row title={<><Icon n={ic} size={16} /> {title}</>} help={help}>
            <Switch label={title} on={on[k] !== false} onChange={(v) => set({ news_alerts: { ...on, [k]: v } })} />
          </Row>
          {k === "search" && on.search !== false && (
            searches.length ? searches.map((q) => (
              <Row key={q} sub title={<span className="rpq words savedq">{q}<button type="button" onClick={() => set({ ripple_alerts: searches.filter((x) => x !== q) })} aria-label={T("Remove {name}", { name: q })}><Icon n="x" size={12} /></button></span>}
                help={T("Alerts when a new story matches. With 3 or 5, it waits until that many match within 2 hours.")}>
                <select value={mins[q.toLowerCase()] || 1} aria-label={T("Alert after")}
                  onChange={(e) => set({ ripple_alert_min: { ...mins, [q.toLowerCase()]: Number(e.target.value) } })}>
                  {[1, 3, 5].map((n) => <option key={n} value={n}>{T("Alert after")} {n === 1 ? T("1 story") : T("{n} stories", { n })}</option>)}
                </select>
              </Row>))
              : <Row sub title={<span className="m">{T("In Ripples, search, then press the bell beside the search box.")}</span>} />
          )}
        </React.Fragment>
      ))}
    </Section>
  );
}

// 💵 Company events (dividend_alerts.py, 6 Dec 2026): off unless switched on (Angus).
function CompanyAlerts({ s, set }) {
  return (
    <Section title={T("Company events")} sub={T("For the assets on your watchlist and in your open positions, at most one of each kind per asset a day. Share splits are always noted, so a jump in the price isn't mistaken for a move.")}>
      <Row title={<><Icon n="calendar" size={16} /> {T("Ex-dividend dates")}</>} help={T("The trading day before a stock goes ex-dividend: the dividend, and roughly how much lower the price usually opens. Off unless you switch it on.")}>
        <Switch label={T("Ex-dividend dates")} on={s.dividend_alerts === true} onChange={(v) => set({ dividend_alerts: v })} />
      </Row>
      <Row title={<><Icon n="user-check" size={16} /> {T("Analyst upgrades, downgrades and big target changes")}</>} help={T("When a firm upgrades or downgrades one of your stocks, or three or more change their price targets the same way in a week.")}>
        <Switch label={T("Analyst upgrades, downgrades and big target changes")} on={s.analyst_alerts !== false} onChange={(v) => set({ analyst_alerts: v })} />
      </Row>
      <Row title={<><Icon n="users" size={16} /> {T("Insider cluster buys")}</>} help={T("When two or more directors or senior staff buy one of your stocks on the open market within two weeks.")}>
        <Switch label={T("Insider cluster buys")} on={s.insider_alerts !== false} onChange={(v) => set({ insider_alerts: v })} />
      </Row>
      <Row title={<><Icon n="gauge" size={16} /> {T("Crowded futures (crypto)")}</>} help={T("When the futures crowd in one of your coins is strongly one-sided (Crowding at −60 or below, or +60 or above), once a day at most. Off unless you switch it on.")}>
        <Switch label={T("Crowded futures (crypto)")} on={s.crowding_alerts === true} onChange={(v) => set({ crowding_alerts: v })} />
      </Row>
    </Section>
  );
}

function Sounds({ s, set }) {
  const p = { ...SOUND_DEFAULTS, ...(s.alert_sound && typeof s.alert_sound === "object" ? s.alert_sound : {}) };
  const names = { ting: T("Ting"), chime: T("Chime"), drop: T("Drop"), pop: T("Pop"), bell: T("Bell") };
  const save = (patch) => set({ alert_sound: { ...p, ...patch } });
  return (
    <Section title={T("Sounds")} sub={T("A short sound when an alert arrives while MarketNavi is open in a browser tab on this computer. Browsers only allow sound after you have clicked once on the page.")}>
      <Row title={<><Icon n="bell-ring" size={16} /> {T("Play a sound for new alerts")}</>}>
        <Switch label={T("Play a sound for new alerts")} on={p.on} onChange={(v) => { save({ on: v }); if (v) playSound(p.news); }} />
      </Row>
      {p.on && [["news", T("News alerts")], ["reading", T("Reading alerts")], ["other", T("Other alerts")]].map(([k, l]) => (
        <Row key={k} sub title={l}>
          <select value={p[k]} onChange={(e) => { save({ [k]: e.target.value }); playSound(e.target.value); }} aria-label={l}>
            {SOUNDS.map((x) => <option key={x} value={x}>{names[x]}</option>)}
          </select>
          <button type="button" className="ghost icon bordered" onClick={() => playSound(p[k])} title={T("Play")} aria-label={T("Play")}><Icon n="play" size={15} /></button>
        </Row>
      ))}
    </Section>
  );
}
