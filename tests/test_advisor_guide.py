"""The Advisor's hand-written guide (advisor.RULES) must not drift from the app.

Every "quoted" button or field name in the guide has to appear somewhere in the app's code, so renaming a button
without updating the guide fails here. The lists of signals, provided Groups and Sets, and the person's own items
are built from the code and their saved items on every question, so they cannot drift.
"""

import re
from pathlib import Path

import advisor

ROOT = Path(__file__).resolve().parent.parent
NOT_UI = {"past patterns, before costs; not a forecast"}      # wording the Advisor is told to use, not a button


def _flat(text: str) -> str:
    return re.sub(r"\s+", " ", text)


def test_quoted_names_in_the_guide_exist_in_the_app():
    src = "".join(_flat(p.read_text(encoding="utf-8")) for p in ROOT.glob("**/*.py")
                  if p.name != "advisor.py" and "tests" not in p.parts and ".venv" not in p.parts)
    src += "".join(_flat(re.sub(r'"\s*\n\s*"', "", p.read_text(encoding="utf-8"))) for p in ROOT.glob("*.py"))
    missing = [q for q in re.findall(r'"([^"]{3,})"', _flat(advisor.RULES)) if q not in NOT_UI and q not in src]
    assert not missing, f"advisor.RULES names things the app no longer shows: {missing}"


def test_built_lists_are_included():
    prompt = advisor.system_prompt([], "u")
    assert "Signals (name, readings" in prompt and "Provided Sets" in prompt and "(none saved yet)" in prompt


def test_the_app_help_and_videos_are_in_the_briefing():
    shared, mine = advisor.system_parts([], "u", "app")
    assert "Help tabs:" in shared and "One scale for every score" in shared        # read from app.py's Help section
    assert "training/v4-radar.mp4" in shared and "Overextended rally" not in shared  # the new app's videos only
    assert "top bar" in mine and "top bar" not in advisor.system_parts([], "u", "lattice")[1]


def test_the_shared_part_is_cached():
    sent = {}

    class Reply:
        status_code = 200

        def json(self):
            return {"content": [{"type": "text", "text": "ok"}]}

    import json as _json

    def post(url, timeout, headers, data):
        sent.update(_json.loads(data))
        return Reply()

    advisor.os.environ["ANTHROPIC_API_KEY"] = "test"
    try:
        assert advisor.ask([], "hi", ("shared", "mine"), post=post) == "ok"
    finally:
        del advisor.os.environ["ANTHROPIC_API_KEY"]
    assert sent["system"][0]["cache_control"] == {"type": "ephemeral"} and sent["system"][1]["text"] == "mine"


def test_screenshots_go_with_the_question_once():
    sent = {}

    class Reply:
        status_code = 200

        def json(self):
            return {"content": [{"type": "text", "text": "ok"}]}

    import json as _json

    def post(url, timeout, headers, data):
        sent.update(_json.loads(data))
        return Reply()

    shot = "data:image/jpeg;base64,AAAA"
    advisor.os.environ["ANTHROPIC_API_KEY"] = "test"
    try:
        advisor.ask([{"role": "user", "content": "before", "images": [shot]}, {"role": "assistant", "content": "a"}],
                    "what is this?", "sys", post=post, images=[shot, "data:text/html;base64,AAAA", shot, shot, shot])
    finally:
        del advisor.os.environ["ANTHROPIC_API_KEY"]
    first, last = sent["messages"][0], sent["messages"][-1]
    assert first["content"] == "before [screenshot attached]"            # earlier pictures are not sent again
    kinds = [b["type"] for b in last["content"]]
    assert kinds == ["image", "image", "text"]                           # the non-image is dropped; at most 3 tried
    assert last["content"][0]["source"] == {"type": "base64", "media_type": "image/jpeg", "data": "AAAA"}


def test_every_link_in_the_new_app_map_opens_a_real_page():
    import re
    from pathlib import Path

    import advisor

    root = Path(__file__).resolve().parent.parent / "web" / "src"
    app = (root / "App.jsx").read_text(encoding="utf-8")
    pages = set(re.findall(r'page === "([a-z]+)"', app))
    sections = {
        "canvas": set(re.findall(r'\["([a-z]+)", "[a-z-]+", \(\) => T\(', (root / "pages/lattice/Lattice.jsx").read_text())),
        "settings": set(re.findall(r'\["([a-z]+)", T\("', (root / "pages/settings/Settings.jsx").read_text())),
        "mood": {"crypto", "stock"}, "journal": {"day", "trades", "review", "overview"}, "help": {"start", "videos", "feedback"},
    }
    links = re.findall(r"\]\(#([a-z]+)(?:/([a-z]+))?\)", advisor.NEW_APP_PAGES)
    assert len(links) > 20
    for page, sub in links:
        assert page in pages, page
        if sub:
            assert sub in sections[page], f"{page}/{sub}"


def test_the_new_app_gets_its_own_help_and_map():
    import advisor

    shared, _ = advisor.system_parts([], "someone", "panel", app="new")
    assert "#canvas/soundings" in shared and "Canvas" in shared
    classic, _ = advisor.system_parts([], "someone", "panel")
    assert "#canvas/soundings" not in classic


def test_the_picture_tags_the_navigator_is_taught_are_the_ones_the_app_draws():
    import re
    from pathlib import Path

    import advisor

    src = (Path(__file__).resolve().parent.parent / "web" / "src" / "components" / "NavVisuals.jsx").read_text()
    drawn = set(re.search(r"export const TAG = /\^\\s\*\\\[\\\[\(([a-z|]+)\)", src).group(1).split("|"))
    taught = set(re.findall(r"\[\[([a-z]+)\b", advisor.NEW_APP_VISUALS))
    assert taught == drawn
    nav = (Path(__file__).resolve().parent.parent / "web" / "src" / "components" / "Navigator.jsx").read_text()
    assert "(" + "|".join(sorted(drawn, key=lambda x: ["asset", "chart", "compare", "history", "sets", "tide"].index(x))) + ")" in nav
