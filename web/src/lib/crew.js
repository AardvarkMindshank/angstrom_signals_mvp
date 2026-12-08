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

// Admins can delete any crew post where they see it (8 Dec 2026), through admin_delete_crew_post (sql/2027-01-17_crew_delete.sql).
let adminCheck = null;
export function useIsAdmin() {
  const [a, setA] = useState(false);
  useEffect(() => {
    let live = true;
    if (!adminCheck) adminCheck = supabase.rpc("is_admin").then(({ data }) => data === true).catch(() => false);
    adminCheck.then((x) => live && setA(x));
    return () => { live = false; };
  }, []);
  return a;
}
export async function removeCrewPost(kind, id) {
  const { error } = await supabase.rpc("admin_delete_crew_post", { p_kind: kind === "chat" ? "chat" : kind === "reply" ? "reply" : "comment", p_id: id });
  if (error) throw error;
}
