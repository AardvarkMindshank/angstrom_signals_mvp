"""The new app's words in each language: every text web/src passes to T(), looked up in the app's locales/ files (the
same translations the classic app uses), written to web/public/words/<code>.json before the build."""
import glob
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, ROOT)
import i18n  # noqa: E402

sources = []
for path in sorted(glob.glob(os.path.join(ROOT, "web", "src", "**", "*.js*"), recursive=True)):
    with open(path, encoding="utf-8") as fh:
        sources.append(fh.read())
out = os.path.join(ROOT, "web", "public", "words")
os.makedirs(out, exist_ok=True)
# 🌍 The market readings' names, group headings and notes come from the server (market_gauges.py, each wrapped in
# mark()); the market sentiment page shows them with T(), so their translations go in too (5 Dec 2026).
import ast  # noqa: E402

def _marked(path: str) -> list[str]:
    with open(path, encoding="utf-8") as fh:
        tree = ast.parse(fh.read())
    return [n.args[0].value for n in ast.walk(tree) if isinstance(n, ast.Call) and getattr(n.func, "id", "") == "mark"
            and n.args and isinstance(n.args[0], ast.Constant) and isinstance(n.args[0].value, str)]

server_texts = _marked(os.path.join(ROOT, "market_gauges.py"))
for lang in i18n.LANGUAGES:
    if lang["code"] == i18n.BASE:
        continue
    words = i18n.js_words(*sources, code=lang["code"])
    have = i18n.catalogue(lang["code"])
    words.update({t: have[t] for t in server_texts if have.get(t)})
    with open(os.path.join(out, f"{lang['code']}.json"), "w", encoding="utf-8") as fh:
        json.dump(words, fh, ensure_ascii=False)
print(f"words for {len(i18n.LANGUAGES) - 1} languages")

# The macro calendar (macro_calendar.py, the same dates Tides uses), for the asset page's "Events ahead".
import macro_calendar  # noqa: E402

data = os.path.join(ROOT, "web", "public", "data")
os.makedirs(data, exist_ok=True)
with open(os.path.join(data, "calendar.json"), "w", encoding="utf-8") as fh:
    json.dump([{"kind": e["kind"], "at": e["at"].isoformat(), "tier": e["tier"], "reference": e["reference"]}
               for e in macro_calendar.events() if e["tier"] != 0], fh)     # the storm-warnings calendar: releases only
print("calendar written")

# Lists the Settings page needs, from the same places the classic app takes them.
import briefing  # noqa: E402
import digest  # noqa: E402

with open(os.path.join(data, "meta.json"), "w", encoding="utf-8") as fh:
    json.dump({"languages": [{k: x[k] for k in ("code", "name", "english", "flag")} for x in i18n.LANGUAGES if x.get("status") == "live"],
               "zones": list(digest.COMMON_ZONES), "voices": briefing.VOICES}, fh, ensure_ascii=False)
print("meta written")
