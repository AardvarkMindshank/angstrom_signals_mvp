// ⚓ The ship's crew in Social (crew_posts.py, 8 Dec 2026): characters who post now and then, written by AI from the
// app's readings. Their accounts are listed in app_settings "crew" ({key: {id, name}}); this maps account id → key.
import { useEffect, useState } from "react";
import { supabase } from "./supabase.js";

let cache = null;
export function crewMap() {
  if (!cache) {
    cache = supabase.from("app_settings").select("value").eq("key", "crew").maybeSingle()
      .then(({ data }) => {
        const m = {};
        Object.entries((data && data.value) || {}).forEach(([k, x]) => { if (x && x.id) m[String(x.id)] = k; });
        return m;
      })
      .catch(() => ({}));
  }
  return cache;
}

export function useCrew() {
  const [m, setM] = useState({});
  useEffect(() => { let live = true; crewMap().then((x) => live && setM(x)); return () => { live = false; }; }, []);
  return m;
}
