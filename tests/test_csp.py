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


def test_the_build_hashes_every_page_and_no_page_has_inline_handlers():
    cfg = (WEB / "vite.config.js").read_text()
    assert 'readdirSync(outDir).filter((f) => f.endsWith(".html"))' in cfg      # all pages, not only index.html
    for page in [WEB / "index.html", *sorted((WEB / "public").glob("*.html"))]:
        text = page.read_text()
        assert not re.search(r"<[^>]+\son[a-z]+\s*=", text), f"{page.name}: inline onclick= etc. would be blocked"
        assert "javascript:" not in text, page.name
