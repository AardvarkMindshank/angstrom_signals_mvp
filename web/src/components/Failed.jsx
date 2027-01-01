import React from "react";
import { T } from "../lib/i18n.js";
import { clock, moment } from "../lib/format.js";

// ⚠️ A read that failed: what couldn't be read, what happened, when, a short code for whoever looks into it, and the way to try again. The
// same everywhere (first on George's page, 30 Dec 2026; every page since 1 Jan 2027). why: lib/service.js whyFailed, or lib/store.js useRead.
export default function Failed({ what, why, again }) {
  const w = why && why.kind ? why : { kind: "failed" };
  const said = { offline: T("Your device is offline."), signin: T("The service couldn't confirm your sign-in. Reload the page, or sign in again."), refused: T("The service refused it: this account isn't allowed to see it."), owner: T("The service couldn't check your account just then."),
    slow: T("The service is running but took too long to answer."), restarted: T("The service restarted at {when}.", { when: clock(w.since) }), down: T("The service isn't answering. It may be restarting."), dropped: T("The connection dropped before the answer came."), failed: T("The service is running, but this read failed.") }[w.kind];
  return <p className="failed" role="alert">{what} {said} {again && <button type="button" className="linkish" onClick={again}>{T("Try again")}</button>}{w.at && <small>{T("At {when}. Code: {code}", { when: moment(w.at), code: w.code })}</small>}</p>;
}
