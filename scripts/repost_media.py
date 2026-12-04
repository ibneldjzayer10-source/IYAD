#!/usr/bin/env python3
"""نقل عام: تنزيل وسائط من روابط مباشرة (فيديو/صور) ثم النشر — حسب ملف الوصف.

المتغيرات:
  MEDIA_URLS   — JSON list أو مفصولة بفاصلة (فيديو و/أو صور؛ الفيديو أولاً إن وُجد)
  CAPTION      — الوصف الكامل (مع الهاشتاجات)
  MEDIA_KIND   — video | image | mixed (تلقائي من الامتداد إن غاب)
  POST_AS      — reels | carousel  (reels إن وُجد فيديو)
  DRY_RUN      —1 = تنزيل وفحص فقط
يتنزيل في CI (IP خادم قد يختلف عن المحلي) → presign → /posts.
"""
import json
import mimetypes
import os
import sys
import urllib.request
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parent.parent
os.chdir(ROOT)

API = "https://zernio.com" + "/api/v1"
KEY = os.environ.get("ZERNIO_KEY")
DRY = os.environ.get("DRY_RUN", "0") == "1"
TARGET_USER = os.environ.get("TARGET_IG_USER", "bmw.legends10").strip()
POST_AS = os.environ.get("POST_AS", "").strip().lower()
CAPTION = os.environ.get("CAPTION", "").strip()
RAW_URLS = os.environ.get("MEDIA_URLS", "").strip()
OUT = ROOT / "repost_dl"
UA = {"User-Agent": ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                     "(KHTML, like Gecko) Chrome/124.0 Safari/537.36"),
      "Referer": "https://www.instagram.com/",
      "Accept-Language": "en-US,en;q=0.9"}

if not KEY and not DRY:
    sys.exit("ZERNIO_KEY غير مضبوط")
if not RAW_URLS or not CAPTION:
    sys.exit("MEDIA_URLS و CAPTION مطلوبان")
Hd = {"Authorization": f"Bearer {KEY}"} if KEY else {}

if RAW_URLS.startswith("["):
    URLS = json.loads(RAW_URLS)
else:
    URLS = [u.strip() for u in RAW_URLS.split(",") if u.strip()]


def fail(msg):
    print(f"❌ {msg}", flush=True)
    sys.exit(1)


def download(url, idx):
    OUT.mkdir(exist_ok=True)
    if not url.startswith("http"):          # ملف محلي من المستودع
        src = Path(url)
        if not src.exists():
            fail(f"ملف مفقود: {src}")
        ext = src.suffix.lower() or ".jpg"
        path = OUT / f"media_{idx:02d}{ext}"
        raw = src.read_bytes()
        if len(raw) < 10000:
            fail(f"ملف صغير: {src}")
        path.write_bytes(raw)
        print(f"[dl] {path.name} (محلي) {len(raw)//1024}KB", flush=True)
        return path
    ext = ".mp4" if ".mp4" in url.split("?")[0].lower() else ".jpg"
    path = OUT / f"media_{idx:02d}{ext}"
    req = urllib.request.Request(url, headers=UA)
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            raw = r.read()
    except Exception as e:
        fail(f"تنزيل {idx}: {e}")
    if len(raw) < 10000:
        fail(f"تنزيل {idx} مرفوض ({len(raw)} بايت): {raw[:80]!r}")
    if ext == ".mp4" and not raw.startswith(b"\x00\x00"):
        # تحقق بسيط من رأس MP4 (ftyp قد يأتي بعد4-12 بايت)
        if b"ftyp" not in raw[:64]:
            fail(f"ليس mp4: {raw[:40]!r}")
    path.write_bytes(raw)
    print(f"[dl] {path.name} {len(raw)//1024}KB", flush=True)
    return path


def presign(path):
    raw = path.read_bytes()
    ct = "video/mp4" if path.suffix == ".mp4" else "image/jpeg"
    r = requests.post(API + "/media/presign", headers=Hd, timeout=60,
                      json={"filename": path.name, "contentType": ct, "size": len(raw)})
    if r.status_code >= 300:
        fail(f"presign: HTTP {r.status_code} {r.text[:200]}")
    pr = r.json()
    url, public = pr.get("uploadUrl"), pr.get("publicUrl")
    if not url or not public:
        fail(f"presign بلا url: {str(pr)[:300]}")
    put = requests.put(url, data=raw, headers={"Content-Type": ct}, timeout=300)
    if put.status_code >= 300:
        fail(f"PUT: HTTP {put.status_code}")
    print(f"[up] {path.name} → {public[:70]}…", flush=True)
    return public, ct


def main():
    paths = [download(u, i + 1) for i, u in enumerate(URLS)]
    has_video = any(p.suffix == ".mp4" for p in paths)
    post_as = POST_AS or ("reels" if has_video else "carousel")
    if DRY:
        print("[DRY] نزّل وفحص — لن يُنشر", flush=True)
        print(f"kind={post_as} files={[p.name for p in paths]}", flush=True)
        sys.exit(0)
    media = []
    for p in paths:
        public, ct = presign(p)
        media.append({"type": "video" if ct == "video/mp4" else "image", "url": public})
    r = requests.get(API + "/accounts", headers=Hd, timeout=30)
    if r.status_code >= 300:
        fail(f"GET /accounts {r.status_code}")
    data = r.json()
    accs = data.get("accounts", data) if isinstance(data, dict) else data
    ig = next((a for a in accs if isinstance(a, dict) and a.get("platform") == "instagram"
               and str(a.get("username", "")).lower() == TARGET_USER.lower()), None)
    ig_id = (ig or {}).get("_id") or (ig or {}).get("id")
    if not ig_id:
        fail(f"لم أجد حساب {TARGET_USER}")
    platform = {"platform": "instagram", "accountId": ig_id}
    if post_as == "reels":
        platform["platformSpecificData"] = {"contentType": "reels"}
    body = {"content": CAPTION, "mediaItems": media,
            "platforms": [platform], "publishNow": True}
    r = requests.post(API + "/posts", headers=Hd, json=body, timeout=300)
    if r.status_code >= 300:
        fail(f"POST /posts: HTTP {r.status_code} {r.text[:400]}")
    post = r.json()
    print("✅ نُشر:", (post.get("post") or post).get("_id") or post, flush=True)


if __name__ == "__main__":
    main()
