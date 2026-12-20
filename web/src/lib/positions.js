import { T } from "./i18n.js";

// 💼 Shared words and colours for positions (Signals › My positions and Trade Log › Open now), trader review 20 Dec 2026.
export const stopTone = (atr) => (atr == null ? "" : atr < 1 ? "bad" : atr < 2 ? "warn" : "");
export const STOP_TIP = () => T("How far the price is from your safety exit (stop-loss), in the asset's usual daily ranges. Under 1: an ordinary day could reach it. A wider safety exit needs a smaller position for the same risk. Shares can open past a safety exit and fill there.");
export const RISK_TIP = () => T("What you would give back or lose if the safety exit (stop-loss) is hit, from today's price, on the full position size, as a share of your whole account (all connected platforms). At least: shares can gap and safety exits can fill worse.");
export const LOCKS_TIP = () => T("The safety exit is past your entry price, so a hit should keep a profit before fees; a gap can fill worse.");
export const PNL_TIP = () => T("Open profit or loss on the full position size (not the margin), after the platform's fees so far.");
