// Stands in for the app's data service in this drawing only: nothing leaves the page.
import { ctxOf } from "./top.jsx";
import { OWN } from "./own.jsx";
export const call = async (path) => {
  if (!path.startsWith("/trade/context")) return { ok: true };
  const c = ctxOf(OWN);
  return { ...c, symbol: "MSFT", regime: "ranging", price_at: "2027-01-05T00:30:00Z", settings: { platform: "etoro", risk: "cautious" }, limits: { total_risk: 5, cluster_risk: 3, position_value: 20 }, readings: { trend: 5, stretch: 5, flow: -30 }, events: [{ name: "US services survey", at: "2027-01-05T15:00:00Z" }, { name: "US consumer sentiment", at: "2027-01-07T15:00:00Z" }],
    platforms: [{ ...c.platforms[0], can_short: true, orders: true, cash: 7100 }] };
};
