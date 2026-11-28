"""Every page of the new app shares one width and keeps room for the scroll bar (29 Nov 2026), so the page, the top
menu and the side panel's divider never jump sideways when moving between pages."""
import os
import re

CSS = open(os.path.join(os.path.dirname(__file__), "..", "web", "src", "style.css"), encoding="utf-8").read()


def test_one_width_for_every_page():
    assert not re.search(r"\.main:has\(", CSS), "a page widens or narrows .main on its own"
    widths = re.findall(r"^\.main\s*\{[^}]*max-width:\s*([0-9]+px)", CSS, re.M)
    assert widths and widths[-1] == "1440px"


def test_room_for_the_scroll_bar():
    assert re.search(r"html\s*\{[^}]*scrollbar-gutter:\s*stable", CSS)
