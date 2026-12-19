import React, { useEffect, useState } from "react";
import { T } from "../../lib/i18n.js";
import FunnelPlace from "./FunnelPlace.jsx";
import { moment } from "../../lib/format.js";
import { assetSets } from "../../lib/service.js";

// Where this asset stands in the member's funnels, stage by stage, as the funnel job last checked it, and each of the
// member's own Sets checked on it right now by MarketNavi's engine (the data service), the same answer as Prism gives.
export default function Sets({ assetKey }) {
  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 30 }}>
      <FunnelPlace assetKey={assetKey} />
      <LiveSets assetKey={assetKey} />
    </div>
  );
}

function LiveSets({ assetKey }) {
  const [got, setGot] = useState(null);
  const [err, setErr] = useState("");
  const [open, setOpen] = useState(null);
  const [round, setRound] = useState(0);
  useEffect(() => {
    // The first check after the service wakes can stall, so one quiet retry before saying so; then a Try again button.
    let live = true; setGot(null); setErr("");
    const go = (n) => assetSets(assetKey).then((g) => live && setGot(g)).catch((e) => {
      if (!live) return;
      if (n < 1 && e.status !== 401 && e.status !== 403) go(n + 1); else setErr(e.status === 0 ? "down" : "fail");
    });
    go(0);
    return () => { live = false; };
  }, [assetKey, round]);
  const ANSWER = { yes: T("Yes"), no: T("No"), unknown: T("Unknown"), long: "▲ " + T("Yes"), short: "▼ " + T("Yes"),
                   both: "▲▼ " + T("Yes"), tight_range: T("Tight range"), per_direction: T("See each side"), not_offered: T("Not offered") };
  const CLASS = { long: "yes", short: "yes", both: "yes" };
  return (
    <section className="card">
      <h2>{T("Your Sets on this asset")}</h2>
      <p className="sub">{T("Each of your own Sets checked on this asset right now, on its usual chart, long and short.")}</p>
      {err ? <p className="sub">{err === "down" ? T("The service that checks Sets isn't reachable just now.") : T("Your Sets couldn't be checked just now. Please try again in a minute.")} <button type="button" className="linkish" onClick={() => setRound(round + 1)}>{T("Try again")}</button></p>
        : !got ? <p className="sub">{T("Checking your Sets… this can take up to a minute the first time.")}</p>
        : !got.sets.length ? <p className="sub">{<a className="linkish" href="#canvas/sets">{T("You haven't made any Sets yet. Build one in Canvas › Signal Sets.")}</a>}</p> : (
          <ol className="fsteps">
            {got.sets.map((x) => (
              <li key={x.id} className={CLASS[x.answer] || x.answer}>
                <span className="fdot" aria-hidden="true" />
                <a className="b linkish" href={`#canvas/sets/saved:${encodeURIComponent(x.id)}`} title={T("Open in Signal Sets")}>{x.name}</a>
                <span className="m">{({ Definite: T("Definite"), Undecided: T("Undecided") })[x.how_sure] || x.how_sure}</span>
                <span className="fans">{ANSWER[x.answer] || "—"}</span>
                {x.long ? [["long", "▲ " + T("Long"), x.long], ["short", "▼ " + T("Short"), x.short]].map(([k, word, side]) => (
                  <span key={k} className="m fline"><b>{`${word}: ${ANSWER[side.answer] || "—"}`}</b>{side.why ? ` · ${(open === x.id + k || side.why.length < 120) ? side.why : side.why.slice(0, 110) + "…"}` : ""}
                    {side.why && side.why.length >= 120 && open !== x.id + k ? <button type="button" className="linkish" onClick={() => setOpen(x.id + k)}> {T("more")}</button> : null}</span>
                )) : null}
                {x.why && !x.long && (open === x.id || x.why.length < 120 ? <span className="m fline">{x.why}</span>
                  : <button type="button" className="linkish fline" style={{ textAlign: "left" }} onClick={() => setOpen(x.id)}>{x.why.slice(0, 110)}… {T("more")}</button>)}
              </li>
            ))}
          </ol>
        )}
      {got && got.at && got.sets && got.sets.length > 0 && <p className="m" style={{ fontSize: 12.5 }}>{T("Checked {when}, on the latest prices then.", { when: moment(got.at) })}</p>}
      {got && got.more > 0 && <p className="sub">{T("Showing your first {n} Sets.", { n: got.sets.length })}</p>}
    </section>
  );
}
