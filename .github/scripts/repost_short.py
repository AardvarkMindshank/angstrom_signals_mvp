"""One-off: 25 Dec's Short again with our own music; the wide video and every other site stay as they are."""
import os, sys, time, json, requests
sys.path.insert(0, os.getcwd())
import social_post as sp
DAY = "2026-12-25"
token = sp._youtube_token()
def info(ids):
    r = requests.get("https://www.googleapis.com/youtube/v3/videos", params={"part": "snippet,status,contentDetails,statistics", "id": ",".join(ids)},
                     headers={"Authorization": f"Bearer {token}"}, timeout=30)
    r.raise_for_status()
    return {v["id"]: {"title": v["snippet"]["title"], **{k: v["status"].get(k) for k in ("uploadStatus", "privacyStatus", "rejectionReason")},
                      "blocked": (v["contentDetails"].get("regionRestriction") or {}), "views": v.get("statistics", {}).get("viewCount")} for v in r.json().get("items", [])}
short = lambda i: {k: (str(v)[:120]) for k, v in i.items()}
ids = sp._get(sp.YT_INDEX).json()[DAY]
now = info([ids["wide"], ids["tall"]])
print("before", {k: short(v) for k, v in now.items()})
old = ids["tall"]
if "#Shorts" not in now.get(old, {}).get("title", ""):
    sys.exit("the recorded Short is not a Short of ours: nothing done")
day, entry, words = sp.latest(DAY)
caps = sp.captions(day, entry, words)
data = open("remix_out/2026-12-25_port.mp4", "rb").read()
got = sp._youtube_upload(token, "", caps["youtube_title"][:88] + " #Shorts", caps["youtube"], ["market outlook", "crypto", "stocks", "bitcoin", "trading", "MarketNavi"], data)
new = got.split()[0]
print("posted", got)
sp.record_youtube({DAY: {"wide": ids["wide"], "tall": new, "title": caps["youtube_title"]}})
index = sp.load_posts()
for e in index.get(DAY, []):
    if e.get("platform") == "youtube":
        e["ids"] = [new if i == old else i for i in e.get("ids") or []]
sp._put_json(sp.POSTS_INDEX, index)
for _ in range(16):
    time.sleep(30)
    v = info([new]).get(new, {})
    if v.get("uploadStatus") == "processed":
        break
time.sleep(120)
v = info([new]).get(new, {})
print("new", short(v))
if v.get("uploadStatus") == "processed" and not v.get("rejectionReason") and not v.get("blocked"):
    print("old Short", old, sp.delete_post("youtube", old))
else:
    print("old Short kept")
