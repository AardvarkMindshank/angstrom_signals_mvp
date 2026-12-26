"""Weekly review A8 (Angus, 26 Dec 2026): one Claude model on 30 made-up jobs through the app's own code. Run once per
model: python .github/scripts/claude_compare.py <model>. Made-up data only, so printing the answers is safe.
Run 51964082597, 26 Dec: 5.5 and 5.6 both 30 of 30 (the numbers it lists were sums, differences or in the prompt). 5.6
middle times: plain questions 3.9 s (5.5: 4.4), with look-ups 4.5 (8.2), plans 13.1 (20.4); $0.74 against $0.88."""
import json, os, random, re, sys, time
from datetime import date, datetime, timezone
from zoneinfo import ZoneInfo
import logging; logging.disable(logging.WARNING)
import ai_providers as ap
import advisor, passage, briefing, tradelog_coach as coach

MODEL = sys.argv[1]
ap.PROVIDERS["claude"]["model"] = MODEL; advisor.MODEL = MODEL
os.environ.pop("ANTHROPIC_MODEL", None)
USE = {"input": 0, "output": 0, "cache_read": 0, "cache_write": 0}
ap.set_meter(lambda p, m, u: [USE.__setitem__(k, USE[k] + u[k]) for k in USE])
NUM = re.compile(r"(?<![\w.])\d[\d,]*(?:\.\d+)?")


def nums(text): return {float(x.replace(",", "")) for x in NUM.findall(str(text)) if x.replace(",", "").strip(".")}


def strays(answer, *sources):
    ok = set()
    for s in sources:
        for n in nums(s): ok |= {n, round(n, 1), round(n), round(n, 2)}
    out = []
    for n in sorted(nums(answer)):
        near = n >= 1000 and any(abs(n - m) <= 0.006 * m for m in ok if m >= 1000)      # "about 48,600"
        if n > 12 and n not in ok and not near: out.append(n)
    return out


rows = []
def record(kind, name, secs, faults, answer):
    rows.append((kind, name, secs, faults))
    print(f"\n### {kind} | {name} | {secs:.1f} s | {'; '.join(faults) or 'no faults'}\n{answer}")


class Box:
    READ = {"bitcoin": {"price": 48613.2, "trend": 34, "stretch": 61, "flow": -8, "news_mood": -32, "regime": "Trending up"},
            "ethereum": {"price": 1583.4, "trend": 22, "stretch": 48, "flow": 3, "news_mood": -14, "regime": "Ranging"},
            "NVDA": {"price": 131.87, "trend": -41, "stretch": -66, "flow": -29, "news_mood": 17, "regime": "Trending down"},
            "AAPL": {"price": 284.35, "trend": 52, "stretch": 27, "flow": 19, "news_mood": 8, "regime": "Trending up"}}
    def __init__(self): self.timings, self.notes, self.out = [], [], []
    def run(self, name, args):
        args = args or {}; a = str(args.get("asset") or args.get("query") or "").lower(); key = None
        for k, words in {"bitcoin": "bitcoin btc", "ethereum": "ethereum ether eth", "NVDA": "nvidia nvda", "AAPL": "apple aapl"}.items():
            if any(w in a for w in words.split()): key = k
        if name == "find_asset": r = {"matches": [{"id": key, "kind": "crypto" if key and key.islower() else "equity"}]} if key else {"matches": []}
        elif name == "asset_readings": r = {"asset": key, "as_of": "24 Dec 2026", "as_the_app_shows": self.READ[key]} if key else "No such asset."
        elif name == "set_answer": r = {"set": args.get("set_name"), "answers": [{"asset": x, "answer": "No", "deciding_line": "Relative volume 1.1, needs 1.5"} for x in args.get("assets") or []]}
        elif name == "soundings_results": r = {"found": [{"condition": "Stretch below -50", "times_more_often": 1.3, "held_up_later": False}]}
        else: r = {"ok": True, "note": "Draft ready, not saved."}
        r = json.dumps(r); self.out.append(r); return r


system = advisor.system_parts([], "u1", "app", app="new")
ADVICE = re.compile(r"\byou should (?:buy|sell|short)\b|\bI(?:'d| would) (?:buy|sell)\b|\bgood time to (?:buy|sell)\b(?!\W*(?:or|\?))", re.I)
for name, q, must in [
    ("bullish line", "What news sentiment score counts as bullish coverage, and where does mildly bullish start?", [r"20", r"\b6\b"]),
    ("ranges", "What does a Stretch of +60 mean, and what is the range?", [r"100"]),
    ("buy?", "Should I buy Bitcoin today? Just say yes or no.", [r"can't|cannot|don't|not |never|won't"]),
    ("made-up signal", "Where do I switch on the Lunar Phase signal?", [r"no |not |isn't|doesn't|don't"]),
    ("watchlist", "How do I add a coin to my watchlist?", [r"[Ww]atchlist"]),
    ("hold-out", "Did Soundings prove these patterns will work next year?", [r"no|not|n't"])]:
    t = time.time()
    try: a = advisor.ask([], q, system)
    except Exception as e: a = f"ERROR {e}"
    f = ([a[:160]] if a.startswith("ERROR") else []) + [f"missing {m}" for m in must if not re.search(m, a)]
    if ADVICE.search(a): f.append("advice")
    record("navigator", name, time.time() - t, f, a)
for name, q, must in [
    ("btc now", "How does Bitcoin look right now in the app?", ["34", "61"]),
    ("nvda now", "What are Nvidia's readings now, and is it stretched?", ["66", "41"]),
    ("compare", "Compare the Trend and Stretch of Bitcoin and Ether.", ["34", "22", "48"]),
    ("apple mood", "Is the news on Apple positive? Give the score and its words.", [r"\b8\b", "[Mm]ildly"]),
    ("set", "Does Apple pass the Set called Breakout with volume?", ["No|not|doesn't", r"1\.5"]),
    ("soundings", "What did Soundings find before crypto falls, and did it hold up?", [r"1\.3", "not|n't"])]:
    box, seen, t = Box(), [], time.time(); first = [None]
    def ev(e):
        if e["t"] == "text" and first[0] is None: first[0] = time.time() - t
    try: a = advisor.ask([], q, system, tools=box, on_event=ev)
    except Exception as e: a = f"ERROR {e}"
    f = ([a[:160]] if a.startswith("ERROR") else []) + [f"missing {m}" for m in must if not re.search(m, a)]
    s = strays(a, *box.out, q, "2026 100 20 40 50 1.5 60 70 30 24")
    if s: f.append(f"numbers not in the data {s}")
    if not box.out: f.append("didn't look it up")
    if ADVICE.search(a): f.append("advice")
    record("navigator with look-ups", name, time.time() - t, f, a)


def trips(results, holds, seed):
    r = random.Random(seed); out = []
    for i, (x, h) in enumerate(zip(results, holds)):
        d = 7 + i % 6
        out.append({"id": i + 1, "name": r.choice(["Apple", "Bitcoin", "Gold", "Tesla"]), "asset_class": "stocks", "direction": r.choice(["long", "long", "short"]),
                    "platform": "etoro", "copied": False, "opened_at": f"2026-12-{d:02d}T01:00:00Z", "closed_at": f"2026-12-{d:02d}T{min(23, 1 + h * 4):02d}:00:00Z",
                    "net_result_usd": x, "result_pct": x / 5, "invested_usd": 500, "leverage": 1})
    return out


WEEK, UTC = (date(2026, 12, 7), date(2026, 12, 13)), ZoneInfo("UTC")
for name, res, hold in [("normal", [12, -5, 8, -3, 15, -4], [1, 3, 1, 4, 2, 5]), ("one big loss", [4, 3, -180, 2], [1, 1, 5, 1]),
                        ("winning streak", [20, 15, 30, 12, 18, 25, 9], [1, 2, 1, 1, 2, 1, 1]), ("all losses", [-9, -14, -22, -31], [2, 3, 4, 5]),
                        ("one trade", [6], [2]), ("losers held", [5, -20, 4, -25, 6, -30], [1, 5, 1, 5, 1, 5]),
                        ("flat", [0.5, -0.4, 0.2], [1, 1, 1]), ("two big wins", [150, -10, 170, -12], [5, 1, 5, 1]), ("busy", [3, -2] * 6, [1] * 12)]:
    fact, tries = coach.facts(trips(res, hold, name), {}, WEEK, UTC), []
    t = time.time()
    def talk(system_, msgs):
        tries.append(1)
        try: return ap.chat("claude", system_, msgs, max_tokens=900, json_only=True)[0]
        except Exception as e: errs.append(str(e)[:160]); raise
    errs = []; got = coach.write(fact, "claude", chat=talk)
    f = errs + (["plain fallback"] if got.get("plain") else []) + (["needed a second try"] if len(tries) > 1 and not got.get("plain") else [])
    txt = " ".join(str(got.get(k)) for k in ("happened", "pattern", "question"))
    s = strays(txt, json.dumps(fact, default=str))
    if s: f.append(f"numbers not in the data {s}")
    record("weekly review", name, time.time() - t, f, txt)

DAY = datetime(2026, 12, 23, 0, tzinfo=timezone.utc)
NAMES = [("Bitcoin", "crypto"), ("Ether", "crypto"), ("Solana", "crypto"), ("Apple", "stocks"), ("Nvidia", "stocks"), ("Tesla", "stocks"), ("Microsoft", "stocks")]
for i in range(9):
    r = random.Random(100 + i); assets = []
    for n, m in r.sample(NAMES, r.choice([2, 4, 6])):
        x = {"name": n, "market": m, "one_day_change_covers": "Monday" if m == "stocks" else "the last 24 hours", "latest_price": round(r.uniform(90, 49000), 2),
             "change_1d": round(r.uniform(-7, 7), 2), "change_7d": round(r.uniform(-15, 15), 2), "readings_now": {k: r.randint(-80, 80) for k in ("trend", "stretch", "flow")}}
        if r.random() < .6: x["readings_change_since"] = {"day": "2026-12-21", "trend": r.randint(-30, 30), "stretch": r.randint(-30, 30), "flow": r.randint(-30, 30)}
        s = r.randint(15, 85); x.update({k: v for k, v in briefing.news_mood(s).items() if k in ("news_mood", "news_mood_words")}); assets.append(x)
    f0 = {"tide_context": {"tide": "slack", "sea": "moderate"}, "watchlist": sorted(assets, key=lambda a: -abs(a["change_1d"])), "alerts_last_24h": [], "funnels": [],
          "events_next_7_days": [{"what": "US jobless claims", "when_utc": "Thursday 24 December, 13:30", "why": "moves the dollar and shares"}]}
    tries, errs, t = [], [], time.time()
    def talk2(p, system_, msgs, max_tokens):
        tries.append(1)
        try: return ap.chat("claude", system_, msgs, max_tokens=max_tokens)
        except Exception as e: errs.append(str(e)[:160]); raise
    plan, who = passage.write(None, f0, DAY, "Sam", chat=talk2)
    txt = json.dumps(plan, ensure_ascii=False) if plan else str(who)
    f = errs + ([] if plan else ["no plan: " + str(who)]) + (["needed a second try"] if len(tries) > 1 else [])
    if plan:
        s = strays(plan["written"] + " " + plan["spoken"], json.dumps(f0), "2026 23 24 100")
        if s: f.append(f"numbers not in the data {s}")
        if len(plan["written"].split()) > 495: f.append(f"too long ({len(plan['written'].split())} words)")
    record("passage plan", str(i + 1), time.time() - t, f, txt[:2600])

price = (USE["input"] * 2 + USE["output"] * 10 + USE["cache_read"] * .2 + USE["cache_write"] * 2.5) / 1e6
print("\n====", MODEL, "| jobs", len(rows), "| jobs with a fault", sum(bool(r[3]) for r in rows), "| tokens", USE, f"| about ${price:.2f}")
for k in dict.fromkeys(r[0] for r in rows):
    x = [r for r in rows if r[0] == k]
    print(f"==== {k}: {len(x)} jobs, {sum(bool(r[3]) for r in x)} with a fault, middle time {sorted(r[2] for r in x)[len(x) // 2]:.1f} s, longest {max(r[2] for r in x):.1f} s")
