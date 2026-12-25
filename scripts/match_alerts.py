"""Check alert sign-ups against the current index.
Usage: BLOB_READ_WRITE_TOKEN=... python3 scripts/match_alerts.py
(Copy the token from Vercel > moneywey > Storage > moneywey-alerts.) Prints who to message and which accounts matched."""
import os, re, json, urllib.request
T = os.environ["BLOB_READ_WRITE_TOKEN"]
req = lambda u: json.load(urllib.request.urlopen(urllib.request.Request(u, headers={"authorization": f"Bearer {T}", "x-api-version": "7"})))
blobs, cursor = [], None
while True:
    page = req("https://vercel.com/api/blob/?prefix=alerts/&limit=1000" + (f"&cursor={cursor}" if cursor else ""))
    blobs += page["blobs"]; cursor = page.get("cursor")
    if not page.get("hasMore"): break
meta = json.load(open("public/data/meta.json")); shards = {}
branches = json.load(open("public/data/branches.json")) if os.path.exists("public/data/branches.json") else []
split = set(meta.get("split", []))
for b in blobs:
    s = json.load(urllib.request.urlopen(b["url"]))
    for name in s["names"]:
        t = [x for x in re.findall(r"[A-Z]{3,}", name.upper().replace("'", ""))]
        if not t: continue
        lead = max(t, key=len); k = (lead[:3] if lead[:2] in split else lead[:2]).lower()
        rows = shards.setdefault(k, json.load(open(f"public/data/s/{k}.json")) if os.path.exists(f"public/data/s/{k}.json") else [])
        hits = [r for r in rows if all(any(w.startswith(x) for w in re.findall(r"[A-Z]+", r[0].replace("'", ""))) for x in t)]
        if hits:
            print(f"{s['contact']} ({s['channel']}): {name}")
            for r in hits[:10]: print("   ", r[0], "·", meta["sources"][r[1]]["bank"], "·", branches[r[2]] if isinstance(r[2], int) and r[2] < len(branches) else r[2])
