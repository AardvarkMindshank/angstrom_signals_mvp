import { currentSettings } from "./account.js";

// ⛵ How the member sails (Angus, 21 Dec 2026): "bareboat" (on your own) or "flotilla" (set-ups and guidance at the
// side); Autopilot and the Fully Fledged Skipper are George's and come later. Saved per member as settings.trade_mode.
// Autopilot is George's page (30 Dec 2026); a ticket opened from there keeps the way used last (ticket_mode).
export const pageMode = () => (["bareboat", "autopilot"].includes(currentSettings().trade_mode) ? currentSettings().trade_mode : "flotilla");
let as = null;                                               // one ticket's own way, for as long as it is open
export const ticketAs = (k) => { as = k; };
export const tradeMode = () => as || ((pageMode() === "autopilot" ? currentSettings().ticket_mode : pageMode()) === "bareboat" ? "bareboat" : "flotilla");
export const modeChoice = (k) => ({ trade_mode: k, ticket_mode: k === "autopilot" ? tradeMode() : k });

// 🎯 Two trade settings, saved per member in Settings › Trading (Angus, 23 Dec 2026; trader and compliance reviews):
// - what happens at take profit 1: "third" (a third closes there, the rest trails: the default), "all" (it all closes
//   there) or "none" (no take profit: it all trails);
// - whether MarketNavi moves the safety exit itself after each close. On by default for the eToro demo; real money
//   stays manual until a lawyer has signed off (it would be managing money).
export const tp1Split = () => { const v = currentSettings().tp1_split; return v === "all" || v === "none" ? v : "third"; };
export const autoTrail = () => currentSettings().auto_trail !== false;
