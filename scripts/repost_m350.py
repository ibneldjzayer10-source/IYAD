#!/usr/bin/env python3
"""نقل منشور @bmw الرسمي (M350 xDrive) إلى حسابنا — صور مُعَدّة + الوصف والهاشتاجات الأصلية.

الصور: assets/m350/*.jpg (4 صور — ضغط/تحويل محلي). الوصف والهاشتاجات منقولون
بشكل حرفي من المنشور الأصلي + سطر اعتماد للمصدر.
DRY_RUN=1 → معاينة فقط.
"""
import os
import sys
from pathlib import Path

import time
import requests
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
os.chdir(ROOT)

API = "https://zernio.com" + "/api/v1"
KEY = os.environ.get("ZERNIO_KEY")
DRY = os.environ.get("DRY_RUN", "0") == "1"
TARGET_USER = os.environ.get("TARGET_IG_USER", "bmw.legends10").strip()
ASSETS = ROOT / "assets" / "m350"
OUT = ROOT / "repost_img"
W, H = 1080, 1350

if not KEY and not DRY:
    sys.exit("ZERNIO_KEY غير مضبوط")
Hd = {"Authorization": f"Bearer {KEY}"} if KEY else {}

BG = (10, 10, 13)
BLUE = (0, 102, 177)
NAVY = (15, 47, 95)
RED = (227, 6, 19)

ORIG_LINK = "https://www.instagram.com/p/DghVnbCiD80/"
CAPTION = (
    "Defining the new era of the sports sedan.\n\n"
    "THE NEW BMW M350 xDrive.\n"
    "#BMW3 #BMW #BMWNewEra #NeueKlasse\n\n"
    "BMW M350 xDrive: WLTP energy consumption combined: 8,2 l/100 km; "
    "WLTP CO₂ emissions combined: 187 g/km; CO2-class: G.\n\n"
    "—\n"
    "📷 Repost from the official @bmw account — all credit to BMW.\n"
    f"Original: {ORIG_LINK}\n"
    "#BMWLegends"
)


def render():
    OUT.mkdir(exist_ok=True)
    paths = sorted(ASSETS.glob("m350_*.jpg"))
    if not paths:
        print("❌ لا صور في assets/m350", flush=True)
        sys.exit(1)
    slides = []
    for i, p in enumerate(paths, 1):
        im = Image.open(p).convert("RGB")
        im.thumbnail((W, H), Image.LANCZOS)
        canvas = Image.new("RGB", (W, H), BG)
        # شريط M يسار (هوية السلسلة)
        d = ImageDraw.Draw(canvas)
        for k, c in enumerate((BLUE, NAVY, RED)):
            d.rectangle([k * 12, 0, k * 12 + 11, H], fill=c)
        x = (W - im.width) // 2
        y = (H - im.height) // 2
        canvas.paste(im, (x, y))
        # علامة صغيرة أسفل يمين
        d.text((W - 60 - 4 * len(f"{i}/{len(paths)}"), H - 52),
               f"{i}/{len(paths)}", fill=(230, 230, 235))
        op = OUT / f"m350_slide_{i:02d}.jpg"
        canvas.save(op, quality=90)
        slides.append(str(op))
    print(f"[render] {len(slides)} شرائح", flush=True)
    return slides


def api_call(fn, what):
    r, last = None, None
    for attempt in range(3):
        try:
            r = fn()
            if r.status_code < 500:
                break
            last = f"HTTP {r.status_code}"
        except requests.RequestException as e:
            last = str(e)
        time.sleep(3 * (attempt + 1))
    if r is None or r.status_code >= 500:
        print(f"❌ {what}: خطأ اتصال بعد3 محاولات — {last}", flush=True); sys.exit(1)
    if r.status_code >= 300:
        print(f"❌ {what}: HTTP {r.status_code} — {r.text[:300]}", flush=True); sys.exit(1)
    return r.json()


def upload_image(path):
    raw = Path(path).read_bytes()
    pr = api_call(lambda: requests.post(
        API + "/media/presign", headers=Hd, timeout=60,
        json={"filename": Path(path).name, "contentType": "image/jpeg",
              "size": len(raw)}), "presign")
    url, public = pr.get("uploadUrl"), pr.get("publicUrl")
    if not url or not public:
        print(f"❌ presign: {str(pr)[:300]}", flush=True)
        sys.exit(1)
    r = requests.put(url, data=raw, headers={"Content-Type": "image/jpeg"}, timeout=120)
    if r.status_code >= 300:
        print(f"❌ PUT: HTTP {r.status_code}", flush=True)
        sys.exit(1)
    return public


def main():
    slides = render()
    if DRY:
        print("[DRY] معاينة فقط", flush=True)
        print(CAPTION, flush=True)
        print("\n".join(slides), flush=True)
        sys.exit(0)
    media = [{"type": "image", "url": upload_image(s)} for s in slides]
    print(f"[upload] {len(media)} صور", flush=True)
    accs_raw = api_call(lambda: requests.get(API + "/accounts", headers=Hd, timeout=30), "GET /accounts")
    accs = accs_raw.get("accounts", accs_raw) if isinstance(accs_raw, dict) else accs_raw
    ig = next((a for a in accs if isinstance(a, dict) and a.get("platform") == "instagram"
               and str(a.get("username", "")).lower() == TARGET_USER.lower()), None)
    ig_id = (ig or {}).get("_id") or (ig or {}).get("id")
    if not ig_id:
        print(f"❌ لم أجد حساب {TARGET_USER}", flush=True)
        sys.exit(1)
    body = {"content": CAPTION, "mediaItems": media,
            "platforms": [{"platform": "instagram", "accountId": ig_id}],
            "publishNow": True}
    post = api_call(lambda: requests.post(API + "/posts", headers=Hd, json=body, timeout=180),
                    "نشر النقل")
    print("✅ نُشر نقل M350:", post.get("_id") or post.get("id") or post, flush=True)


if __name__ == "__main__":
    main()
