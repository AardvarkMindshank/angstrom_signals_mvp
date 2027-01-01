"""The web app reads and saves one way (docs/design/reading_and_saving.md, 1 Jan 2027). These stop the three habits that lost members' work or told a
failure as a fact: taking an answer from the database without looking at its error, turning a failed read into "nothing", and saving a whole row."""
import json
import pathlib
import re
import shutil
import subprocess

import pytest

SRC = pathlib.Path(__file__).resolve().parent.parent / "web" / "src"
FILES = [p for p in SRC.rglob("*.js*") if "generated" not in p.parts and "admin" not in p.parts]
# Extras that say nothing when they can't be read, each looked at on 1 Jan 2027 (sign-in's own calls never say "none" either).
LEFT_OUT = {"GettingStarted.jsx", "Push.jsx", "TradeShare.jsx", "MemberCard.jsx", "TwoStep.jsx", "Nda.jsx", "SignIn.jsx", "App.jsx", "founders.js", "crew.js", "unread.js", "mentions.js",
            "service.js", "supabase.js", "Ripples.jsx", "TradeLog.jsx", "OpenNow.jsx", "DailyLog.jsx", "Snapshot.jsx", "Settings.jsx", "Mood.jsx", "Tides.jsx", "Trade.jsx", "TradeTicket.jsx"}


def _hits(pattern, skip=()):
    out = []
    for p in FILES:
        if p.name in skip:
            continue
        text = p.read_text()
        out += [f"{p.relative_to(SRC)}:{text.count(chr(10), 0, m.start()) + 1} {m.group(0)[:80]}" for m in re.finditer(pattern, text)]
    return out


def test_no_answer_is_taken_without_its_error():
    bad = _hits(r"const \{ data \} = await |\.then\(\(\{ data \}\)", LEFT_OUT)
    assert not bad, "use read(), rows() or one() from lib/store.js:\n" + "\n".join(bad)


def test_a_failed_read_is_never_turned_into_nothing():
    bad = _hits(r"(?:journalDays|tradesByDay|connections|preferences|alertPrefs|profile|journalReviews|myPriceAlerts|loadNote|openPositions|drawings)\([^\n]{0,60}\)\.(?:then\([^\n]{0,80}\)\.)?catch\(\(\) => (?:\(?\{|\[|null|set\w+\((?:\[\]|\{\}|null))")
    assert not bad, "show components/Failed.jsx, or mark it extra():\n" + "\n".join(bad)


def test_rows_a_member_edits_are_saved_only_through_the_store():
    tables = "user_preferences|journal_days|chart_drawings|trade_notes|trade_plans|profiles"
    bad = [h for h in _hits(rf'from\("(?:{tables})"\)\s*\.(?:upsert|update|insert)\(') if not h.startswith("lib/store.js")]
    assert not bad, "use save() or saveKeys() from lib/store.js:\n" + "\n".join(bad)


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_merging_keeps_both_devices_work():
    text = (SRC / "lib" / "store.js").read_text()
    code = text[text.index("const same ="):text.index("// save(table, key")].replace("export function", "function")
    cases = [  # before, after, stored now -> saved
        ([], [1], [2], [2, 1]), ([1, 2], [1], [1, 2, 3], [1, 3]), ({"a": 1, "b": 2}, {"a": 1, "b": 3}, {"a": 9, "b": 2}, {"a": 9, "b": 3}),
        ({"a": 1}, {}, {"a": 1, "c": 2}, {"c": 2}), ([1, 2], [2, 1], [1, 2], [2, 1]), (None, {"a": 1}, None, {"a": 1}), ("x", "y", "z", "y"), ("x", "x", "z", "z"),
        # a point ticked here and a point added there
        ([{"t": "x", "s": None}], [{"t": "x", "s": "k"}], [{"t": "x", "s": None}, {"t": "y", "s": None}], [{"t": "x", "s": "k"}, {"t": "y", "s": None}]),
        # a drawing removed here, another moved there
        ([{"id": 1, "p": 5}, {"id": 2, "p": 6}], [{"id": 1, "p": 5}], [{"id": 1, "p": 7}, {"id": 2, "p": 6}], [{"id": 1, "p": 7}]),
        # two alert ticks under one setting
        ({"n": {"mine": ["a"]}}, {"n": {"mine": ["a", "b"]}}, {"n": {"mine": ["a", "c"], "on": True}}, {"n": {"mine": ["a", "c", "b"], "on": True}})]
    script = code + f"\nconst u=(x)=>x===null?undefined:x; console.log(JSON.stringify({json.dumps(cases)}.map(([b,a,n])=>merged(u(b),a,u(n)))))"
    got = json.loads(subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True).stdout)
    assert got == [c[3] for c in cases]


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_a_typed_price_is_read_as_it_was_meant():
    code = (SRC / "lib" / "typed.js").read_text().replace("export function", "function")
    cases = [("49.500", 50800, 49500), ("49.500", 48.9, 49.5), ("49,500", 50800, 49500), ("49,500", 48.9, 49.5), ("0,512", 0.5, 0.512), ("0,512", None, 0.512), ("0.512", None, 0.512),
             ("85000", 50800, 85000), ("$12,500.5", 12000, 12500.5), ("12.500,5", 12000, 12500.5), ("1.234.567", None, 1234567), ("1,0546", 1.05, 1.0546), ("1,250", None, 1250), ("1.250", None, 1.25),
             ("49’500", 50000, 49500), ("-5", 5, None), ("1,2,3", 5, None), ("1.2,3.4", 5, None), ("abc", 5, None), ("", 5, None), (".5", 0.5, 0.5), ("5.", 5, None)]
    out = subprocess.run(["node", "-e", code + f"\nconsole.log(JSON.stringify({json.dumps(cases)}.map(([t,n])=>{{const v=typed(t,n);return isNaN(v)?null:v}})))"], capture_output=True, text=True, check=True).stdout
    assert json.loads(out) == [c[2] for c in cases]


def test_no_text_hides_from_the_translators():
    """i18n.py's collector skips a text with a backslash in it, so the price alert's safety note stayed English in all 11 languages."""
    bad = [h for h in _hits(r'T\("(?:[^"\\]|\\.)*\\"(?:[^"\\]|\\.)*"') if "admin" not in h]
    assert not bad, "use “ ” inside a text, not \\\":\n" + "\n".join(bad)


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_a_check_in_keeps_what_another_device_saved_meanwhile():
    text = (SRC / "pages" / "journal" / "DailyLog.jsx").read_text()
    code = text[text.index("const withEdits ="):text.index("function useCheckIn")]
    script = code + """
const d0 = {mood: null, note: "", tags: ["a"], plan: [{t: "x", s: null}]};
let e = editsOf({...d0, mood: 4, tags: ["a", "b"], plan: [{t: "x", s: "k"}]}, d0);
const d1 = {mood: null, note: "from the phone", tags: ["a", "c"], plan: [{t: "x", s: null}, {t: "y", s: null}]};      // stored meanwhile
console.log(JSON.stringify([withEdits(d1, e), editsOf(withEdits(d1, e), withEdits(d1, e))]));"""
    row, left = json.loads(subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True).stdout)
    assert row == {"mood": 4, "note": "from the phone", "tags": ["a", "c", "b"], "plan": [{"t": "x", "s": "k"}, {"t": "y", "s": None}]} and left == {}


def test_a_page_with_its_own_copy_of_a_list_says_what_it_showed():
    """Without it, a second change takes out what another device added in between (the code review of 1 Jan 2027)."""
    for file, call in (("pages/settings/Settings.jsx", "saveSettings(updates, was)"), ("components/Social.jsx", "{ favourites: f }, mine)"), ("components/Social.jsx", "blocked_names: n }, mine)"),
                       ("components/MemberCard.jsx", "saveSettings(patch, mine"), ("pages/ripples/Ripples.jsx", "{ ripple_alerts: savedQ })"), ("pages/signals/Signals.jsx", "{ table_columns: o.chosen })"),
                       ("pages/trade/George.jsx", "{ george: six(was) })"), ("pages/trade/George.jsx", "{ george_counted: counted })"), ("pages/asset/pro/Pro.jsx", 'chart_liq: has("liq") })'), ("components/GettingStarted.jsx", "{ onboarding: saved })")):
        assert call in (SRC / file).read_text(), (file, call)


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_drawings_from_two_devices_survive_saving_and_undo():
    store = (SRC / "lib" / "store.js").read_text()
    engine = (SRC / "pages" / "asset" / "pro" / "engine.js").read_text()
    code = store[store.index("const same ="):store.index("// save(table, key")].replace("export function", "function")
    code += engine[engine.index("const copied ="):engine.index("// ------------------------------------------------------------------ the toolbar")]
    script = code + """
const T = (x) => x, DRAW_STORE = { assets: new Map() };
let db = [{ id: "Y" }];                                            // the phone drew Y after this chart was opened
const s = { asset: "k", items: [], history: [], status: () => {}, repaint: () => {}, save: async (items, was) => { await new Promise((r) => setTimeout(r, 30)); db = merged(was, items, db); return { items: db, updated_at: "x" }; } };
const rec = { items: [], was: [], live: s }; DRAW_STORE.assets.set("k", rec);
const set = (items, remember = true) => { if (remember) s.history.push(s.items.slice()); s.items = items; rec.items = items; saveDrawings(s); };
const wait = (ms) => new Promise((r) => setTimeout(r, ms)), ids = (x) => x.map((i) => i.id).sort().join("");
(async () => {
  const out = [];
  set([{ id: "X" }]); await wait(850); out.push(ids(db), ids(s.items));
  set(s.history.pop(), false); await wait(850); out.push(ids(db));   // Undo
  set([...s.items, { id: "Z" }]); await wait(715); set(s.items.filter((i) => i.id !== "Z")); await wait(900); out.push(ids(db));   // erased while it was saving
  console.log(JSON.stringify(out));
})();"""
    got = json.loads(subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True).stdout)
    assert got == ["XY", "XY", "Y", "Y"]


def test_each_day_has_its_own_check_in_form():
    """Without the key, saving Friday and tapping Thursday before the answer put Thursday's note on Friday (code review, 1 Jan 2027)."""
    assert "<CheckIn key={day} row={row}" in (SRC / "pages" / "journal" / "DailyLog.jsx").read_text()
