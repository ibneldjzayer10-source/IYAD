#!/usr/bin/env python3
"""منشور كاروسيل «أهم 10 أشياء» — صور مُجلوبة من الويب في كل مرة (Wikimedia Commons).

لا يستخدم أي صورة محفوظة في الحساب. ينشر على حساب EN المستهدف.
"""
import glob
import json
import os
import re
import sys
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

import time
import requests
from PIL import Image, ImageDraw, ImageFont, ImageFilter

ROOT = Path(__file__).resolve().parent.parent
os.chdir(ROOT)

API = "https://zernio.com" + "/api/v1"
KEY = os.environ.get("ZERNIO_KEY")
DRY = os.environ.get("DRY_RUN", "0") == "1"
TARGET_USER = os.environ.get("TARGET_IG_USER", "bmw.legends10").strip()
UA = {"User-Agent": "BMWLegendsCarousel/1.0 (contact: workspace)"}
N_SLIDES = 10

if not KEY and not DRY:
    sys.exit("ZERNIO_KEY غير مضبوط")
H = {"Authorization": f"Bearer {KEY}"} if KEY else {}


def fail(msg):
    print(f"❌ {msg}", flush=True)
    sys.exit(1)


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
        fail(f"{what}: خطأ اتصال بعد3 محاولات — {last}")
    if r.status_code >= 300:
        fail(f"{what}: HTTP {r.status_code} — {r.text[:300]}")
    try:
        return r.json()
    except ValueError:
        fail(f"{what}: غير JSON")


print(f"[start-carousel] dry_run={DRY} target={TARGET_USER}", flush=True)

cars = json.loads(Path("data/carousel_cars.json").read_text(encoding="utf-8"))["cars"]
idx = datetime.now(timezone.utc).timetuple().tm_yday % len(cars)
car = cars[idx]
items = car["items"][:N_SLIDES]
if len(items) < N_SLIDES:
    fail(f"{car['name']}: عناصر <{N_SLIDES}")
print(f"[car] {car['name']} ({len(items)} عناصر)", flush=True)

# ---------- بحث وتنزيل الصور من الويب (كل مرة) ----------
def commons_search(query, want=N_SLIDES + 6):
    q = urllib.parse.urlencode({
        "action": "query", "generator": "search", "gsrsearch": f"{query}",
        "gsrnamespace": "6", "gsrlimit": "24", "prop": "imageinfo",
        "iiprop": "url|extmetadata|size|mime", "iiurlwidth": "1500",
        "format": "json"})
    req = urllib.request.Request("https://commons.wikimedia.org/w/api.php?" + q, headers=UA)
    with urllib.request.urlopen(req, timeout=30) as r:
        data = json.loads(r.read().decode())
    pages = (data.get("query", {}).get("pages", {}) or {})
    out = []
    for p in pages.values():
        ii = (p.get("imageinfo") or [{}])[0]
        url = ii.get("thumburl") or ii.get("url")
        mime = (ii.get("mime") or "").lower()
        if not url:
            continue
        if mime and mime not in ("image/jpeg", "image/png"):
            continue
        if not mime and not re.search(r"\.(jpe?g|png)(\?|$)", url, re.I):
            continue
        if (ii.get("width") or 0) < 900:
            continue
        meta = ii.get("extmetadata", {})
        out.append({
            "url": url,
            "title": p.get("title", ""),
            "artist": re.sub(r"<[^>]+>", "", (meta.get("Artist", {}) or {}).get("value", ""))[:60],
            "license": (meta.get("LicenseShortName", {}) or {}).get("value", ""),
        })
    return out[:want]


print(f"[search] ويب: {car['query']} …", flush=True)
try:
    candidates = commons_search(car["query"])
except Exception as e:
    fail(f"بحث الويب فشل: {e}")
if len(candidates) < 4:
    fail(f"صور ويب <4 ({len(candidates)})")

os.makedirs("carousel_img", exist_ok=True)
for old in glob.glob("carousel_img/*"):
    os.remove(old)
picked, seen = [], set()
for c in candidates:
    if len(picked) >= N_SLIDES:
        break
    if c["url"] in seen:
        continue
    seen.add(c["url"])
    try:
        req = urllib.request.Request(c["url"], headers=UA)
        with urllib.request.urlopen(req, timeout=30) as r:
            blob = r.read()
    except Exception:
        continue
    if len(blob) < 60_000:
        continue
    dest = Path("carousel_img") / f"c{len(picked):02d}.jpg"
    dest.write_bytes(blob)
    try:
        Image.open(dest).verify()
    except Exception:
        dest.unlink(missing_ok=True)
        continue
    c["path"] = str(dest)
    picked.append(c)
if len(picked) < min(8, N_SLIDES):
    fail(f"صور صالحة <{N_SLIDES} ({len(picked)})")
print(f"[images] {len(picked)} صورة من الويب", flush=True)
for c in picked[:4]:
    print(f"   · {c['title'][:50]} | {c['license']} | {c['artist'][:30]}", flush=True)

# ---------- بناء الشرائح ----------
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
if not os.path.exists(FONT):
    alt = sorted(glob.glob("/usr/share/fonts/**/*.ttf", recursive=True))
    if not alt:
        fail("لا يوجد خط")
    FONT = alt[0]
W, HGT = 1080, 1350  # 4:5 فيد

slides = []
for i, (item, c) in enumerate(zip(items, picked)):
    im = Image.open(c["path"]).convert("RGB")
    bg = im.resize((W, HGT), Image.LANCZOS).filter(ImageFilter.GaussianBlur(radius=30))
    bg = Image.blend(bg, Image.new("RGB", (W, HGT), (8, 10, 18)), 0.55)
    fitted = im.copy()
    fitted.thumbnail((int(W * 0.97), int(HGT * 0.58)), Image.LANCZOS)
    x = (W - fitted.width) // 2
    y = int(HGT * 0.14)
    canvas = bg.copy()
    canvas.paste(fitted, (x, y))
    d = ImageDraw.Draw(canvas)
    num = N_SLIDES - i  # تنازلي10 → 1
    fnum = ImageFont.truetype(FONT, 150)
    d.text((50, 20), str(num), font=fnum, fill=(255, 220, 60, 255),
           stroke_width=6, stroke_fill=(0, 0, 0, 255))
    # نص العنصر
    hf = 52
    while hf > 28:
        f = ImageFont.truetype(FONT, hf)
        bb = d.textbbox((0, 0), item, font=f)
        if bb[2] - bb[0] <= W - 120:
            break
        hf -= 3
    # لف يدوي
    words, lines, cur = item.split(), [], ""
    for w in words:
        trial = (cur + " " + w).strip()
        bb = d.textbbox((0, 0), trial, font=f)
        if bb[2] - bb[0] <= W - 120:
            cur = trial
        else:
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    panel_h = 90 + 62 * len(lines)
    ty = HGT - panel_h - 40
    d.rounded_rectangle((40, ty, W - 40, ty + panel_h), radius=24, fill=(0, 15, 35, 235))
    yy = ty + 34
    for ln in lines[:5]:
        bb = d.textbbox((0, 0), ln, font=f)
        d.text(((W - (bb[2] - bb[0])) // 2, yy), ln, font=f, fill=(255, 255, 255, 255))
        yy += 62
    d.text((50, HGT - 46), f"BMW Legends · {car['name']}", font=ImageFont.truetype(FONT, 28),
           fill=(200, 200, 200, 255))
    out = f"carousel_img/slide_{i:02d}.jpg"
    canvas.save(out, quality=87)
    slides.append(out)
print(f"[slides] {len(slides)} شريحة", flush=True)

# ---------- الوصف ----------
date_s = datetime.now(timezone.utc).strftime("%b %d")
list_txt = "\n".join(f"{N_SLIDES - i}. {it}" for i, it in enumerate(items))
caption = (f"{car['name']} — Top 10 things rivals wish they had\n\n{list_txt}\n\n"
           f"💾 Save this · 💬 Which one impressed you most?\n\n")
_n0 = caption.count("#")
_add = []
for _h in ["#BMWLegends", "#BMW", "#carlist", "#bmwlover", "#caredit"]:
    if len(_add) + _n0 >= 5:
        break
    if _h.lower() not in caption.lower():
        _add.append(_h)
caption += " ".join(_add)
print(f"[caption] {caption[:200]}…", flush=True)

if DRY:
    print("[DRY] لن يُنشر — الشرائح محلياً:", flush=True)
    for s in slides:
        print("  ", s, flush=True)
    sys.exit(0)

# ---------- رفع + نشر ----------
def upload_image(path):
    raw = Path(path).read_bytes()
    pr = api_call(lambda: requests.post(
        API + "/media/presign", headers=H, timeout=60,
        json={"filename": Path(path).name, "contentType": "image/jpeg",
              "size": len(raw)}), "presign")
    url = pr.get("uploadUrl")
    public = pr.get("publicUrl")
    if not url or not public:
        fail(f"presign بلا url: {str(pr)[:300]}")
    r = requests.put(url, data=raw, headers={"Content-Type": "image/jpeg"}, timeout=120)
    if r.status_code >= 300:
        fail(f"PUT الصورة: HTTP {r.status_code} — {r.text[:200]}")
    return public


media = []
for s in slides:
    media.append({"type": "image", "url": upload_image(s)})
print(f"[upload] {len(media)} صور مرفوعة", flush=True)

accs_raw = api_call(lambda: requests.get(API + "/accounts", headers=H, timeout=30), "GET /accounts")
accs = accs_raw.get("accounts", accs_raw) if isinstance(accs_raw, dict) else accs_raw
ig = None
if TARGET_USER:
    ig = next((a for a in accs if isinstance(a, dict) and a.get("platform") == "instagram"
               and str(a.get("username", "")).lower() == TARGET_USER.lower()), None)
    if ig is None:
        fail(f"لم أجد حساب {TARGET_USER}")
else:
    ig = next((a for a in accs if isinstance(a, dict) and a.get("platform") == "instagram"), None)
ig_id = (ig or {}).get("_id") or (ig or {}).get("id")
if not ig_id:
    fail("لا يوجد حساب")

body = {
    "content": caption,
    "mediaItems": media,
    "platforms": [{"platform": "instagram", "accountId": ig_id}],
    "publishNow": True,
}
post = api_call(lambda: requests.post(API + "/posts", headers=H, json=body, timeout=180),
                "نشر الكاروسيل")
print("✅ نُشر الكاروسيل:", post.get("_id") or post.get("id") or post, flush=True)
