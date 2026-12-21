import { currentSettings } from "./account.js";

// ⛵ How the member sails (Angus, 21 Dec 2026): "bareboat" (on your own) or "flotilla" (set-ups and guidance at the
// side); Autopilot and the Fully Fledged Skipper are George's and come later. Saved per member as settings.trade_mode.
export const tradeMode = () => (currentSettings().trade_mode === "bareboat" ? "bareboat" : "flotilla");
