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
        ("trending-audio", f"/accounts/{acc}/instagram/audio", {"type": "trending", "limit": 8}),
    ]:
        res = call(path, params)
        out = json.dumps(res, ensure_ascii=False)
        print(f"[{label}] {out[:1200]}", flush=True)
