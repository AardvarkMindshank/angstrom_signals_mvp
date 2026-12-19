"""Builds the trade ticket mock-up (docs/design/trade.md): the app's own style.css and Lucide icons around
trade_ticket_body.html.   python docs/design/drafts/trade_ticket_build.py OUT.html"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
icons_js = (ROOT / "web/src/generated/icons.js").read_text()
ICONS = {m.group(1): m.group(2).replace('\\"', '"') for m in re.finditer(r'^"([a-z0-9-]+)": "(.*)",?$', icons_js, re.M)}
body = (Path(__file__).parent / "trade_ticket_body.html").read_text()
used = set(re.findall(r'(?:ic|it|it2)\("([a-z0-9-]+)"', body)) | set(re.findall(r'\["([a-z0-9-]+)", "', body))
body = body.replace("__ICONS__", json.dumps({k: ICONS[k] for k in sorted(used) if k in ICONS}))
css = (ROOT / "web/src/style.css").read_text()
page = ("<meta charset=\"utf-8\">\n<meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">\n<title>Trade ticket mock-up</title>\n<meta name=\"claude:search\" content=\"A clickable mock-up of a trading app's trade ticket: open a laddered trade from a chart, manage and close it, with a price chart of the plan and an insights panel beside it. Switch between desktop and iPhone views. Example data only.\">\n"
        '<link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=Montserrat:wght@600;700&display=swap" rel="stylesheet">\n'
        f"<style>{css}\nbody{{background:var(--ang-page)}}</style>\n{body}")
Path(sys.argv[1]).write_text(page)
print("wrote", sys.argv[1], len(page))
