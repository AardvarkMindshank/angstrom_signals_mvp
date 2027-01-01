"""Read-only: what in the live database still holds saved Groups, Sets, Radar scans, funnels or drafts, and which of
them reference given signal ids (and at which version). Counts only (public repo): no names, ids or owners."""
import json
import os
import sys

import requests

URL, KEY = os.environ["SUPABASE_URL"].rstrip("/"), os.environ["SUPABASE_SERVICE_ROLE_KEY"]
H = {"apikey": KEY, "Authorization": f"Bearer {KEY}"}
SIGNALS = sys.argv[1:] or ["tides.storm", "dates.rate_decision", "dates.earnings"]


def rows(table, select="*"):
    out, start = [], 0
    while True:
        r = requests.get(f"{URL}/rest/v1/{table}?select={select}", headers={**H, "Range": f"{start}-{start + 999}"}, timeout=60)
        if r.status_code >= 400:
            print(f"{table}: can't read ({r.status_code})")
            return None
        page = r.json()
        out += page
        if len(page) < 1000:
            return out
        start += 1000


def refs(obj, found):
    """Every {"id": <signal>, "version": n} anywhere in a JSON body."""
    if isinstance(obj, dict):
        if obj.get("id") in SIGNALS:
            found.add(f"{obj['id']}@{obj.get('version')}")
        for v in obj.values():
            refs(v, found)
    elif isinstance(obj, list):
        for v in obj:
            refs(v, found)
    elif isinstance(obj, str) and obj[:1] in "{[":
        try:
            refs(json.loads(obj), found)
        except ValueError:
            pass


def report(name, items, owned):
    if items is None:
        return
    mine = [x for x in items if owned(x)]
    print(f"{name}: {len(items)} rows, {len(mine)} saved by members")
    for who, group in (("members'", mine), ("MarketNavi's", [x for x in items if not owned(x)])):
        tally = {}
        for x in group:
            f = set()
            refs(x, f)
            for k in f:
                tally[k] = tally.get(k, 0) + 1
        for k in sorted(tally):
            print(f"   {who} rows referencing {k}: {tally[k]}")


cfg = rows("analysis_configs")
owners = {c["id"]: c.get("owner_id") for c in cfg or []}
report("analysis_configs (Groups and Sets)", cfg, lambda c: c.get("owner_id") is not None)
report("analysis_config_versions", rows("analysis_config_versions"), lambda v: owners.get(v.get("config_id")) is not None)
report("prism_scans (Radar)", rows("prism_scans"), lambda s: s.get("builtin") is None)
report("funnels", rows("funnels"), lambda f: f.get("owner_id") is not None)
report("editor_drafts", rows("editor_drafts"), lambda d: True)
