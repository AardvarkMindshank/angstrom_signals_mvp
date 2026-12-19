"""The app's Content-Security-Policy (security review, 19 Dec 2026): scripts only from the site and the page's own
inline scripts by hash, worked out by the build (web/vite.config.js, plugin csp-header)."""

import re
from pathlib import Path

WEB = Path(__file__).resolve().parents[1] / "web"


def test_the_build_writes_the_header():
    cfg = (WEB / "vite.config.js").read_text()
    assert "csp-header" in cfg and "plugins: [react(), stamp, csp]" in cfg
    for part in ("script-src 'self' ", "object-src 'none'", "base-uri 'self'", "frame-ancestors 'self'"):
        assert part in cfg


def test_the_page_has_no_inline_handlers_the_policy_would_block():
    page = (WEB / "index.html").read_text()
    assert not re.search(r"<[^>]+\son[a-z]+\s*=", page), "inline onclick= etc. would be blocked by script-src"
    assert not re.search(r"javascript:", page)
