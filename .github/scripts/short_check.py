"""One-off, read-only: is the reposted Short blocked anywhere?"""
import os, sys, requests
sys.path.insert(0, os.getcwd())
import social_post as sp
r = requests.get("https://www.googleapis.com/youtube/v3/videos", params={"part": "status,contentDetails", "id": "h_7P88dJdv4,7bPzwpS-3IQ"},
                 headers={"Authorization": f"Bearer {sp._youtube_token()}"}, timeout=30)
r.raise_for_status()
items = r.json().get("items", [])
print("found", len(items))
for v in items:
    print({k: v["status"].get(k) for k in ("uploadStatus", "privacyStatus", "rejectionReason")}, "region", str(v["contentDetails"].get("regionRestriction"))[:200])
