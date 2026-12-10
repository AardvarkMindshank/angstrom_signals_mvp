import React, { useEffect, useState } from "react";
import { T } from "../../lib/i18n.js";
import { dayMonthYear, moment } from "../../lib/format.js";
import { call } from "../../lib/service.js";
import Icon from "../../components/Icon.jsx";
import AboutUs from "../help/About.jsx";
import { VERSION, BUILD_NO, COMMIT, BUILT_AT, releases, published, txt, versionLine } from "../../lib/release.js";

// 🏷️ Settings → About & release notes (6 Dec 2026, the approved "Release notes" mock-up): exactly what is running and
// when it went live, a one-tap line for support, and every release's notes, newest first. Admins also see each
// release's internal notes (never shown to members).
export default function About({ account }) {
  const [rel, setRel] = useState(null);
  const [pub, setPub] = useState(undefined);
  const [svc, setSvc] = useState(undefined);
  const [copied, setCopied] = useState(false);
  const [shut, setShut] = useState({});
  useEffect(() => {
    releases(true).then(setRel);
    published().then(setPub);
    call("/health", { timeout: 15000 }).then(setSvc).catch(() => setSvc(null));
  }, []);
  const list = (rel && rel.releases) || [];
  const latest = list[0];
  const behind = pub && pub.number && pub.number > BUILD_NO;
  const admin = !!(account && account.admin);
  const copy = () => { try { navigator.clipboard.writeText(versionLine()); setCopied(true); setTimeout(() => setCopied(false), 2000); } catch (e) { /* no clipboard */ } };
  return (
    <div className="about">
      <section className="aboutcard">
        <div className="aboutrow">
          <div className="aboutbadge" aria-hidden="true"><img src={`${import.meta.env.BASE_URL}logo.png?v=b2`} alt="" /></div>
          <div>
            <div className="aboutver">MarketNavi {VERSION || "—"}</div>
            <div className="m">{T("Build {n}", { n: BUILD_NO })}{latest && latest.version === VERSION ? ` · ${T("released {d}", { d: dayMonthYear(latest.date) })}` : ""}</div>
          </div>
        </div>
        {pub === undefined ? null : behind
          ? <a className="aboutok behind" href="#" onClick={(e) => { e.preventDefault(); window.location.reload(); }}><Icon n="refresh-cw" size={14} /> {T("A newer build ({n}) is ready: refresh to load it", { n: pub.number })}</a>
          : <span className="aboutok"><Icon n="check" size={14} /> {T("You're on the latest version")}</span>}
        <div className="aboutfacts">
          <span>{T("This build")}</span><b>{BUILD_NO}{BUILT_AT ? ` · ${T("went live {when}", { when: moment(BUILT_AT) })}` : ""}</b>
          <span>{T("Data service")}</span><b>{svc === undefined ? "…" : !svc ? T("not reachable just now") : svc.commit && COMMIT && svc.commit === COMMIT ? T("same build, running") : T("running (updated separately)")}</b>
          <span>{T("Copy for support")}</span>
          <b><button type="button" className="linkish aboutcopy" onClick={copy} title={T("Copies the version and build, for a question or a problem report")}>{versionLine()} <Icon n={copied ? "check" : "copy"} size={13} /></button></b>
        </div>
      </section>

      <AboutUs brand={false} />

      <h2>{T("Release notes")}</h2>
      {!rel ? <p className="sub">{T("Loading…")}</p> : (
        <div className="rels">
          {list.map((r, i) => {
            const isShut = shut[r.version] ?? i > 0;
            return (
              <section key={r.version} className="rel">
                <button type="button" className="relhead" aria-expanded={!isShut} onClick={() => setShut((s) => ({ ...s, [r.version]: !isShut }))}>
                  <div><b>{r.version}</b><div className="m">{dayMonthYear(r.date)} · {i === 0 ? T("builds {a}–{b}", { a: r.first_build || 1, b: Math.max(r.build || 0, BUILD_NO) }) : T("builds {a}–{b}", { a: r.first_build || 1, b: (list[i - 1].first_build || r.build) - 1 })}</div></div>
                  {i === 0 ? <span className="reltag">{T("Latest")}</span> : <Icon n={isShut ? "chevron-down" : "chevron-up"} size={16} />}
                </button>
                {!isShut && (
                  <div className="relbody">
                    {(r.highlights || []).length > 0 && <div className="relsec"><h3>{T("Highlights")}</h3><ul>{r.highlights.map((h, k) => <li key={k}><b>{txt(h.title)}.</b> {txt(h.text)}</li>)}</ul></div>}
                    {[["new", T("New")], ["improved", T("Improved")], ["fixed", T("Fixed")]].map(([k, name]) => (r[k] || []).length > 0 && (
                      <div key={k} className="relsec"><h3>{name}</h3><ul>{r[k].map((x, n) => <li key={n}>{txt(x)}</li>)}</ul></div>
                    ))}
                    {r.readings && <div className="relcall"><b>{T("Changes to readings and signals")}</b>{txt(r.readings)}</div>}
                    {admin && (r.internal || []).length > 0 && <div className="relsec relint"><h3>{T("Internal (admins only)")}</h3><ul>{r.internal.map((x, n) => <li key={n}>{txt(x)}</li>)}</ul></div>}
                  </div>
                )}
              </section>
            );
          })}
          {rel.earlier && (
            <section className="rel">
              <button type="button" className="relhead" aria-expanded={!!shut.earlier} onClick={() => setShut((s) => ({ ...s, earlier: !s.earlier }))}>
                <div><b>{txt(rel.earlier.title)}</b><div className="m">{txt(rel.earlier.when)}</div></div>
                <Icon n={shut.earlier ? "chevron-up" : "chevron-down"} size={16} />
              </button>
              {shut.earlier && <div className="relbody"><p className="sub" style={{ margin: 0 }}>{txt(rel.earlier.text)}</p></div>}
            </section>
          )}
        </div>
      )}
      <p className="sub">{T("Updates between releases go live as soon as they're ready and are listed in the next release's notes. Questions about a change? Ask the Navigator or use Help.")}</p>
    </div>
  );
}
