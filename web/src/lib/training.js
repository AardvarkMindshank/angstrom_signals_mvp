import { useEffect, useState } from "react";
import * as acct from "./account.js";

// ✅ What a member has done of the training (10 Dec 2026): "<kind>:<id>" in the account's settings, training_done
// ("video:g1-welcome"; later "quiz:start", "task:…", "award:…"), so the ticks follow them to every device.
// A video counts once 80% of it has played.
let done = null, loading = null;
const listeners = new Set();
const emit = () => listeners.forEach((f) => f());

export function loadDone() {
  if (!loading) {
    loading = acct.preferences()
      .then((p) => { done = new Set(((p && p.settings) || {}).training_done || []); emit(); return done; })
      .catch(() => { done = done || new Set(); loading = null; return done; });
  }
  return loading;
}

export function markDone(id) {
  loadDone().then(async (d) => {
    if (d.has(id)) return;
    d.add(id);
    emit();
    try {
      const s = ((await acct.preferences()) || {}).settings || {};
      await acct.saveSettings({ training_done: Array.from(new Set([...(s.training_done || []), ...d])) });
    } catch (e) { /* kept on this device for now; saved with the next one */ }
  });
}

export function useTraining() {
  const [, bump] = useState(0);
  useEffect(() => {
    const f = () => bump((n) => n + 1);
    listeners.add(f);
    loadDone();
    return () => { listeners.delete(f); };
  }, []);
  return done || new Set();
}
