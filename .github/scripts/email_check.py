"""📬 What happened to the emails we sent lately (Resend's own record): when, the subject, the recipient's domain only,
and the last delivery event (delivered, bounced, complained, delivery_delayed...). For "I didn't get it" questions.
The repository and its logs are public, so a recipient's address is never printed: only its domain and a short
fingerprint (the same address always gives the same fingerprint, so one person's emails can be told apart).

    RESEND_API_KEY=... python .github/scripts/email_check.py [how many, default 40]
"""
import hashlib
import os
import sys

import requests

key = os.environ["RESEND_API_KEY"].strip()
n = int(sys.argv[1]) if len(sys.argv) > 1 else 40
r = requests.get("https://api.resend.com/emails", params={"limit": min(n, 100)},
                 headers={"Authorization": f"Bearer {key}"}, timeout=30)
print("List:", r.status_code)
if not r.ok:
    print(r.text[:300])
    sys.exit(1)
for e in r.json().get("data") or []:
    to = e.get("to") or []
    who = ", ".join(f"{hashlib.sha256(a.lower().encode()).hexdigest()[:6]}@{a.split('@')[-1]}" for a in to)
    detail = ""
    if e.get("last_event") in (None, "", "bounced", "delivery_delayed", "failed", "suppressed"):
        d = requests.get(f"https://api.resend.com/emails/{e['id']}", headers={"Authorization": f"Bearer {key}"}, timeout=30)
        if d.ok:
            detail = " " + str({k: v for k, v in d.json().items() if k in ("last_event", "scheduled_at")})
    print(f"{str(e.get('created_at'))[:19]} | {e.get('last_event')} | {who} | {str(e.get('subject'))[:70]}{detail}")
