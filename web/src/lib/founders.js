// 🏅 Founding members (10 Dec 2026): a numbered badge (#01, #02…) beside the photo. The numbers are in app_settings
// "founders" ({user id: number}), set by an admin in Admin › Members (sql/2027-01-25_founding_members.sql).
import { useEffect, useState } from "react";
import { supabase } from "./supabase.js";

let cache = null;
export function founderMap(fresh = false) {
  if (!cache || fresh) {
    cache = supabase.from("app_settings").select("value").eq("key", "founders").maybeSingle()
      .then(({ data }) => {
        const m = {};
        Object.entries((data && data.value) || {}).forEach(([id, n]) => { if (Number(n) > 0) m[String(id)] = Number(n); });
        return m;
      })
      .catch(() => ({}));
  }
  return cache;
}

export function useFounders() {
  const [m, setM] = useState({});
  useEffect(() => {
    let live = true;
    const get = (fresh) => founderMap(fresh).then((x) => live && setM(x));
    get(false);
    const again = () => get(true);
    window.addEventListener("mn:founders", again);
    return () => { live = false; window.removeEventListener("mn:founders", again); };
  }, []);
  return m;
}

export const founderNo = (n) => `#${String(n).padStart(2, "0")}`;
