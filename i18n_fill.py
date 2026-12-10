"""
🌐 Fills in missing translations with the app's AI (10 Dec 2026, for Help v2's 224 new texts; it serves every later
text change too). For each live language: the texts i18n_check says are missing, sent in batches with a glossary of
the app's own terms as that language already has them, so Tides, Ripples, Canvas, Trend, Stretch, Flow, Sonar and the
rest stay consistent. A translation is kept only when its {placeholders} match the English exactly and it isn't
empty; anything refused stays in English (as now) and is listed. Writes locales/<code>.json (indent 2, trailing
newline). `--dry` prints what would be asked.
"""
from __future__ import annotations

import json
import os
import re
import sys

import i18n
import i18n_check

BATCH = 40
GLOSSARY = ["Snapshot", "Watchlists", "Tides", "Ripples", "Canvas", "Journal", "Trend", "Stretch", "Flow", "Sonar",
            "Signal Groups", "Signal Sets", "Radar Scan", "Funnels", "Soundings", "Candidates", "Navigator",
            "Passage Plan", "Morning Outlook", "Daily log", "Trade log", "Review", "Market sentiment", "Settings",
            "Alerts & email", "Visualize History", "Max pain", "Drivers", "Bullish", "Bearish", "Tide", "Sea state",
            "Storm warning", "tailwind", "headwind", "Yes", "No", "Unknown", "Pro", "Technical", "Simple"]
PLACEHOLDER = re.compile(r"\{[^{}]*\}")


def ask(lang_name: str, glossary: dict, texts: list[str]) -> dict:
    import ai_providers

    prompt = (f"Translate these user-interface texts of MarketNavi, a market-signals app, from English into {lang_name}. "
              "Plain, friendly, short sentences for traders who may be new; keep the meaning exact. Keep every "
              "placeholder in curly braces exactly as it is (e.g. {name}), keep numbers, symbols (−, +, %, →, ⚡, emoji) "
              "and Markdown. Use these existing translations of the app's own terms:\n"
              + json.dumps(glossary, ensure_ascii=False)
              + "\nReply with one JSON object only, mapping each English text to its translation:\n"
              + json.dumps(texts, ensure_ascii=False))
    text, _ = ai_providers.chat("claude", "You translate app interface text. Reply with JSON only.",
                                [{"role": "user", "content": prompt}], max_tokens=8000, json_only=True, timeout=180)
    return json.loads(text[text.find("{"): text.rfind("}") + 1])


def fill(code: str, dry: bool = False) -> tuple[int, list[str]]:
    lang = next(x for x in i18n.LANGUAGES if x["code"] == code)
    path = os.path.join(i18n.LOCALES, f"{code}.json")
    have = json.load(open(path, encoding="utf-8"))
    missing = i18n_check.report(code)["missing"]
    glossary = {w: have[w] for w in GLOSSARY if have.get(w)}
    kept, refused = 0, []
    for i in range(0, len(missing), BATCH):
        part = missing[i:i + BATCH]
        if dry:
            print(code, len(part), part[:2])
            continue
        try:
            got = ask(lang["english"], glossary, part)
        except Exception as exc:
            print(f"{code}: batch {i // BATCH + 1} failed ({str(exc)[:120]})")
            refused += part
            continue
        for en in part:
            tr = got.get(en)
            if isinstance(tr, str) and tr.strip() and sorted(PLACEHOLDER.findall(tr)) == sorted(PLACEHOLDER.findall(en)):
                have[en] = tr
                kept += 1
            else:
                refused.append(en)
    if not dry and kept:
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(json.dumps(have, ensure_ascii=False, indent=2) + "\n")
    return kept, refused


def main(argv: list[str]) -> int:
    dry = "--dry" in argv
    codes = [a for a in argv if not a.startswith("--")] or \
        [x["code"] for x in i18n.LANGUAGES if x.get("status") == "live" and x["code"] != "en"]
    total = 0
    for code in codes:
        kept, refused = fill(code, dry)
        total += kept
        print(f"{code}: {kept} filled, {len(refused)} left in English")
        for en in refused[:5]:
            print(f"   left: {en[:90]}")
    print(f"i18n fill: {total} translations added")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
