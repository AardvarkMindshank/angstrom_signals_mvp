"""One way for the service and the background jobs to change some of a member's settings (1 Jan 2027, docs/design/reading_and_saving.md).
Before: each read the whole settings object and wrote it all back, so a choice the member made in between was lost. settings_put
(sql/2027-02-16_settings_and_funnel_guards.sql) changes only the settings named, and only if they are still as they were read."""
TRIES = 4


def change(db, user_id: str, fn, job: bool = False) -> dict:
    """fn(settings as they are now) -> {setting: new value}. job: the background jobs' service key, which names the member."""
    for _ in range(TRIES):
        rows = db.table("user_preferences").select("settings").eq("user_id", user_id).limit(1).execute().data or []
        now = rows[0].get("settings") if rows else None
        now = now if isinstance(now, dict) else {}
        new = fn(now)
        if not new:
            return now
        got = db.rpc("settings_put", {"p_was": {k: now.get(k) for k in new}, "p_set": new, **({"p_user": user_id} if job else {})}).execute().data
        if got is not None:
            return got
    raise RuntimeError("settings changed elsewhere")
