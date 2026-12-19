#!/usr/bin/env python3
"""مجس إشعارات زرنيو: أفضل توقيت + جمهور نشط + صوت رائج + تحليلات."""
import json, os, sys, urllib.request, urllib.error

KEY = os.environ.get("ZERNIO_KEY", "")
API = "https://zernio.com/api/v1"
ACCTS = {"EN": "6b11745b87bfbc9f800c8eb6", "AR": "6b002c0ff210ad9fac0f5a4e"}

def call(path, params=None):
    url = API + path
    if params:
        url += "?" + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, headers={"Authorization": f"Bearer {KEY}"})
    try:
        with urllib.request.urlopen(req, timeout=45) as r:
            return json.loads(r.read().decode())
    except urllib.error.HTTPError as e:
        return {"_error": e.code, "_body": e.read().decode()[:300]}
    except Exception as e:
        return {"_error": str(e)}

if not KEY:
    sys.exit("ZERNIO_KEY missing")

import urllib.parse
for name, acc in ACCTS.items():
    print(f"\n===== {name} ({acc}) =====", flush=True)
    for label, path, params in [
        ("best-time", "/analytics/best-time", {"accountId": acc, "platform": "instagram"}),
        ("online-followers", f"/analytics/instagram/online-followers", {"accountId": acc}),
        ("account-insights", f"/analytics/instagram/account-insights", {"accountId": acc}),
        ("format-breakdown", "/analytics/format-breakdown", {"accountId": acc, "platform": "instagram"}),
        ("posting-frequency", "/analytics/posting-frequency", {"accountId": acc, "platform": "instagram"}),
        ("trending-audio", f"/accounts/{acc}/instagram/audio", {"audioType": "music", "limit": 8}),
    ]:
        res = call(path, params)
        out = json.dumps(res, ensure_ascii=False)
        print(f"[{label}] {out[:1200]}", flush=True)

    # آخر المنشورات: العنوان + وقت النشر + أي رابط/إحصاءات في الكائن
    posts_res = call("/posts", {"accountId": acc, "limit": 6})
    plist = posts_res.get("posts", posts_res) if isinstance(posts_res, dict) else posts_res
    if isinstance(plist, list):
        for p in plist:
            if not isinstance(p, dict):
                continue
            content = str(p.get("content") or "").replace("\n", " | ")[:90]
            print(f"[post] {p.get('createdAt')} st={p.get('status')} :: {content}", flush=True)
            for pl in (p.get("platforms") or []):
                if not isinstance(pl, dict):
                    continue
                scalars = {k: v for k, v in pl.items()
                           if k not in ("accountId", "_id") and not isinstance(v, (dict, list))}
                print(f"[plat] keys={sorted(pl.keys())} scalars={json.dumps(scalars, ensure_ascii=False)[:350]}", flush=True)
        newest = next((p for p in plist if isinstance(p, dict)), None)
        if newest:
            keys = sorted(newest.keys())
            print(f"[post-keys] {keys}", flush=True)
            interesting = {k: newest.get(k) for k in keys
                           if any(t in k.lower() for t in ("url", "link", "insight", "stat", "count", "id"))}
            print(f"[post-meta] {json.dumps(interesting, ensure_ascii=False)[:900]}", flush=True)
    else:
        print(f"[recent-posts] {json.dumps(posts_res, ensure_ascii=False)[:400]}", flush=True)
