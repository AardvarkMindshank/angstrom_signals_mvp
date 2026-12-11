import { useEffect, useState } from "react";

// ⟳ Live pages (11 Dec 2026, Angus: "make everything as live as possible"). A number that goes up by one every
// LIVE_MS while the page is on screen, and straight away when it comes back after more than a minute away. A page
// puts it in an effect's dependencies to fetch again quietly. Prices behind it are refreshed every 5 minutes.
export const LIVE_MS = 5 * 60000;

export function useLiveTick(ms = LIVE_MS) {
  const [tick, setTick] = useState(0);
  useEffect(() => {
    let last = Date.now();
    const bump = () => { last = Date.now(); setTick((t) => t + 1); };
    const timer = setInterval(() => { if (document.visibilityState === "visible") bump(); }, ms);
    const back = () => { if (document.visibilityState === "visible" && Date.now() - last > 60000) bump(); };
    document.addEventListener("visibilitychange", back);
    window.addEventListener("focus", back);
    return () => { clearInterval(timer); document.removeEventListener("visibilitychange", back); window.removeEventListener("focus", back); };
  }, [ms]);
  return tick;
}
