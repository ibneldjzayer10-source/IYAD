#!/usr/bin/env python3
"""بوستر إنفوغرافيك: كل أجيال BMW M5 من E28 إلى G90 — بصور حقيقية + مواصفات.

كل تشغيل يجلب صورة جيل من الويب (Wikimedia Commons) — لا صور مكتبة.
DRY_RUN=1 → معاينة فقط. بدونه → يرفع وينشر كاروسيل على حساب EN.
المواصفات مُتحقَّق منها من bmw-m.com + Wikipedia (نوفمبر2026).
"""
import json
import os
import re
import sys
import urllib.parse
import urllib.request
import time
from pathlib import Path

import requests
from PIL import Image, ImageDraw, ImageFont, ImageOps

ROOT = Path(__file__).resolve().parent.parent
os.chdir(ROOT)

API = "https://zernio.com" + "/api/v1"
KEY = os.environ.get("ZERNIO_KEY")
DRY = os.environ.get("DRY_RUN", "0") == "1"
TARGET_USER = os.environ.get("TARGET_IG_USER", "bmw.legends10").strip()
OUT = ROOT / "lineage_img"
PHOTOS = OUT / "_photos"
W, H = 1080, 1350
PHOTO_H = 600
UA = {"User-Agent": "BMWLegendsLineage/1.0 (contact: workspace)"}

if not KEY and not DRY:
    sys.exit("ZERNIO_KEY غير مضبوط")
Hd = {"Authorization": f"Bearer {KEY}"} if KEY else {}

BG = (10, 10, 13)
CARD = (22, 22, 28)
TXT = (245, 245, 247)
DIM = (150, 150, 162)
BLUE = (0, 102, 177)
NAVY = (15, 47, 95)
RED = (227, 6, 19)
ACC = (94, 178, 232)

FB = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
FR = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"

GENS = [
    dict(code="E28", gen="1ST GENERATION", years="1984–1988",
         engine="M88/3 · 3.5 L I6", power="286 hp", hp=286,
         torque="340 Nm", acc="6.5 s", vmax="245 km/h",
         gearbox="5-speed manual", drive="Rear-wheel",
         built="2,241 built",
         note="Hand-built on the M1's engine — the fastest sedan of its time."),
    dict(code="E34", gen="2ND GENERATION", years="1988–1995",
         engine="S38 · 3.6 / 3.8 L I6", power="315 → 340 hp", hp=340,
         torque="360 → 400 Nm", acc="6.3 → 5.9 s", vmax="250 km/h",
         gearbox="5 / 6-speed manual", drive="Rear-wheel",
         built="12,254 built",
         note="First M5 Touring (1992) — the last hand-built M5 era."),
    dict(code="E39", gen="3RD GENERATION", years="1998–2003",
         engine="S62 · 4.9 L V8", power="400 hp", hp=400,
         torque="500 Nm", acc="≈4.9 s", vmax="250 km/h",
         gearbox="6-speed manual", drive="Rear-wheel",
         built="20,482 built",
         note="First V8 M5 · double VANOS · built on the normal line."),
    dict(code="E60", gen="4TH GENERATION", years="2005–2010",
         engine="S85 · 5.0 L V10", power="507 hp", hp=507,
         torque="520 Nm", acc="4.7 s", vmax="250 km/h",
         gearbox="7-speed SMG III", drive="Rear-wheel",
         built="20,589 built",
         note="First production V10 sedan — blocks from BMW's F1 program."),
    dict(code="F10", gen="5TH GENERATION", years="2011–2016",
         engine="S63 · 4.4 L TT V8", power="560 hp", hp=560,
         torque="680 Nm", acc="4.3 s", vmax="305 km/h *",
         gearbox="7-speed M DCT", drive="Rear-wheel",
         built="19,533 built",
         note="First turbocharged M5 — the last rear-wheel-drive era."),
    dict(code="F90", gen="6TH GENERATION", years="2017–2023",
         engine="S63 · 4.4 L TT V8", power="600 – 627 hp", hp=627,
         torque="750 Nm", acc="3.4 s (Comp 3.3)", vmax="305 km/h *",
         gearbox="8-speed automatic", drive="M xDrive AWD",
         built="Competition · CS",
         note="First AWD M5 — M xDrive with a dedicated 2WD mode."),
    dict(code="G90", gen="7TH GENERATION", years="2024 –",
         engine="S68 · 4.4 L TT V8 PHEV", power="727 hp", hp=727,
         torque="1,000 Nm", acc="3.5 s", vmax="305 km/h *",
         gearbox="8-speed automatic", drive="M xDrive AWD",
         built="Plug-in hybrid",
         note="Most powerful M5 ever — ~69 km of silent electric range."),
]
assert [g["hp"] for g in GENS] == sorted(g["hp"] for g in GENS), "قوة تصاعدية"

CAPTION = (
    "BMW M5 — every generation with photos, first to last ⬇️\n\n"
    "Seven generations, seven photos, full specs on every card: engine, power, "
    "torque, 0–100, top speed, gearbox, drive and production numbers. "
    "E28 → G90: 286 hp → 727 hp across four decades.\n\n"
    "Which M5 is YOUR favorite? 👇 Drop it in the comments 👇\n\n"
    "#BMW #M5 #E28 #E34 #E39 #E60 #F10 #F90 #G90 #BMWLegends"
)


def f(size, bold=True):
    return ImageFont.truetype(FB if bold else FR, size)


def wrap(draw, text, font, maxw):
    words, lines, cur = text.split(), [], ""
    for w in words:
        t = (cur + " " + w).strip()
        if draw.textlength(t, font=font) <= maxw:
            cur = t
        else:
            if cur:
                lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


# ---------- صور الأجيال من الويب (Commons) ----------
def commons_search(query, want=14):
    q = urllib.parse.urlencode({
        "action": "query", "generator": "search", "gsrsearch": query,
        "gsrnamespace": "6", "gsrlimit": "40", "prop": "imageinfo",
        "iiprop": "url|extmetadata|size|mime", "iiurlwidth": "1600",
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
            "w": ii.get("width") or 0,
            "h": ii.get("height") or 0,
            "artist": re.sub(r"<[^>]+>", "", (meta.get("Artist", {}) or {}).get("value", ""))[:60],
            "license": (meta.get("LicenseShortName", {}) or {}).get("value", ""),
        })
    return out[:want]


def _pick(cands, code):
    """القبول الوحيد الآمن: العنوان يذكر M5 وكود الجيل معاً — لا صورة جيل بديل."""
    strong = [c for c in cands if code in c["title"].upper() and "M5" in c["title"].upper()]
    strong.sort(key=lambda c: (c["w"] >= c["h"], c["w"]), reverse=True)
    return strong[0] if strong else None


def _download(best, code):
    try:
        req = urllib.request.Request(best["url"], headers=UA)
        with urllib.request.urlopen(req, timeout=60) as r:
            raw = r.read()
        PHOTOS.mkdir(parents=True, exist_ok=True)
        (PHOTOS / f"{code}.jpg").write_bytes(raw)
        img = Image.open(PHOTOS / f"{code}.jpg").convert("RGB")
        img = ImageOps.fit(img, (W, PHOTO_H), method=Image.LANCZOS, centering=(0.5, 0.45))
        img.save(OUT / f"_fit_{code}.jpg", quality=90)
        print(f"[rights] {code}: {best['title']} | {best['artist']} | {best['license']}", flush=True)
        return OUT / f"_fit_{code}.jpg"
    except Exception as e:
        print(f"[photo] {code}: تحميل فشل {e}", flush=True)
        return None


def fetch_all_photos():
    """بحث موحّد يغطي الأجيال المتاحة + نداء احتياطي بنَمَس لكل جيل ناقص.
    الصور الملائمة مخزَّنة محلياً (لا إعادة جلب عند إعادة التشغيل)."""
    photos = {}
    for g in GENS:
        cached = OUT / f"_fit_{g['code']}.jpg"
        if cached.exists() and cached.stat().st_size > 20000:
            photos[g["code"]] = cached
    if len(photos) == len(GENS):
        print(f"[photo] {len(photos)}/7 من الذاكرة المحلية", flush=True)
        return photos
    try:
        cands = commons_search("BMW M5", want=40)
    except Exception as e:
        print(f"[photo] البحث الموحّد فشل ({e})", flush=True)
        cands = []
    for g in GENS:
        hit = _pick(cands, g["code"])
        if hit:
            photos[g["code"]] = _download(hit, g["code"])
    for g in GENS:                      # احتياطي للناقص
        code = g["code"]
        if photos.get(code):
            continue
        for attempt, q in enumerate([f"BMW M5 {code}", f"BMW M5 ({code})", f"{code} BMW M5 series"]):
            time.sleep(12 + attempt * 8)  # نَمَس طويل ضد 429
            try:
                hit = _pick(commons_search(q, want=20), code)
            except Exception as e:
                print(f"[photo] {code}: محاولة {attempt + 1} فشلت ({e})", flush=True)
                continue
            if hit:
                photos[code] = _download(hit, code)
                break
    return photos


# ---------- الرسم ----------
def new_slide():
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    for i, c in enumerate((BLUE, NAVY, RED)):
        d.rectangle([i * 12, 0, i * 12 + 11, H], fill=c)
    return img, d


def footer(d, right_text):
    d.text((60, H - 56), "@bmw.legends10", font=f(26, False), fill=DIM)
    w = d.textlength(right_text, font=f(26, True))
    d.text((W - 60 - w, H - 56), right_text, font=f(26, True), fill=ACC)


def dots(d, active, y=None):
    y = y if y is not None else H - 50
    n = len(GENS)
    total = n * 26
    x0 = (W - total) // 2
    for i in range(n):
        c = ACC if i == active else (70, 70, 80)
        d.ellipse([x0 + i * 26, y, x0 + i * 26 + 14, y + 14], fill=c)


def scrim(img, top, height):
    """تدرّج أسود شفاف فوق الصورة لوضوح النص."""
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    od = ImageDraw.Draw(ov)
    for i in range(height):
        a = int(235 * (i / height) ** 1.5)
        od.line([(0, top + i), (W, top + i)], fill=(0, 0, 0, a))
    img.alpha_composite(ov)


def slide_cover():
    img, d = new_slide()
    d.text((70, 80), "BMW LEGENDS · SPEC SHEET", font=f(30), fill=ACC)
    d.text((70, 130), "BMW M5", font=f(150), fill=TXT)
    d.text((70, 300), "EVERY GENERATION", font=f(56), fill=TXT)
    d.text((70, 375), "E28 → G90 · 1984 – today", font=f(36, False), fill=DIM)
    x0, y_base, bar_w, gap = 95, 1060, 100, 36
    max_hp = GENS[-1]["hp"]
    for i, g in enumerate(GENS):
        bh = int(g["hp"] / max_hp * 560)
        x = x0 + i * (bar_w + gap)
        color = RED if i == len(GENS) - 1 else BLUE
        d.rounded_rectangle([x, y_base - bh, x + bar_w, y_base], radius=10, fill=color)
        lab = str(g["hp"])
        lw = d.textlength(lab, font=f(30))
        d.text((x + (bar_w - lw) / 2, y_base - bh - 44), lab, font=f(30), fill=TXT)
        cw = d.textlength(g["code"], font=f(30))
        d.text((x + (bar_w - cw) / 2, y_base + 14), g["code"], font=f(30), fill=TXT)
        lines = g["years"].replace("–", "\n").split("\n")
        for j, ln in enumerate(lines[:2]):
            yw = d.textlength(ln, font=f(20, False))
            d.text((x + (bar_w - yw) / 2, y_base + 56 + j * 24), ln, font=f(20, False), fill=DIM)
    d.text((70, 460), "MAX OUTPUT (hp)", font=f(26, False), fill=DIM)
    footer(d, "Photos + full specs inside →")
    return img


def slide_gen(i, g, photo_path):
    img = Image.new("RGBA", (W, H), BG + (255,))
    # شريط M
    stripe = Image.new("RGBA", (36, H), (0, 0, 0, 0))
    sd = ImageDraw.Draw(stripe)
    for k, c in enumerate((BLUE, NAVY, RED)):
        sd.rectangle([k * 12, 0, k * 12 + 11, H], fill=c + (255,))
    img.alpha_composite(stripe)

    if photo_path and Path(photo_path).exists():
        photo = Image.open(photo_path).convert("RGB").resize((W, PHOTO_H), Image.LANCZOS)
        img.paste(photo, (0, 0))
        scrim(img, PHOTO_H - 240, 240)
    else:
        ImageDraw.Draw(img).rectangle([0, 0, W, PHOTO_H], fill=(26, 28, 34, 255))

    d = ImageDraw.Draw(img)
    # شريط السنوات فوق الصورة (يمين)
    yp = f(30)
    pw = d.textlength(g["years"], font=yp) + 40
    d.rounded_rectangle([W - 55 - pw, 40, W - 55, 92], radius=26, fill=(0, 0, 0, 170),
                        outline=(255, 255, 255, 200), width=2)
    d.text((W - 55 - pw + 20, 51), g["years"], font=yp, fill=TXT)
    # الكود فوق أسفل الصورة
    d.text((60, PHOTO_H - 210), f"GEN {i + 1} / 7 · {g['gen']}", font=f(26), fill=ACC)
    d.text((56, PHOTO_H - 175), g["code"], font=f(120), fill=TXT)

    # لوحة المواصفات
    y0 = PHOTO_H + 24
    # أبطال: القوة + التسارع
    d.text((60, y0), g["power"], font=f(54), fill=ACC)
    d.text((60, y0 + 66), "MAX OUTPUT", font=f(22, False), fill=DIM)
    acc_txt = g["acc"].split(" (")[0]
    aw = d.textlength(acc_txt, font=f(54))
    alab = "0 – 100 KM/H"
    alw = d.textlength(alab, font=f(22, False))
    d.text((W - 60 - aw, y0), acc_txt, font=f(54), fill=ACC)
    d.text((W - 60 - alw, y0 + 66), alab, font=f(22, False), fill=DIM)

    rows = [("ENGINE", g["engine"]), ("TORQUE", g["torque"]),
            ("TOP SPEED", g["vmax"]), ("GEARBOX", g["gearbox"]),
            ("DRIVE", g["drive"]), ("PRODUCTION", g["built"])]
    y = y0 + 130
    for lab, val in rows:
        d.text((60, y), lab, font=f(23, False), fill=DIM)
        vf = f(31)
        vw = d.textlength(val, font=vf)
        if vw > 520:
            vf = f(25)
            vw = d.textlength(val, font=vf)
        d.text((W - 60 - vw, y - 5), val, font=vf, fill=TXT)
        d.line([60, y + 44, W - 60, y + 44], fill=(40, 40, 48), width=2)
        y += 62

    # الملاحظة
    note_font = f(26, False)
    nl = wrap(d, g["note"], note_font, W - 160)[:2]
    box_h = 36 + len(nl) * 34
    ny = y + 14
    d.rounded_rectangle([60, ny, W - 60, ny + box_h], radius=16, fill=CARD)
    for j, ln in enumerate(nl):
        d.text((88, ny + 18 + j * 34), ln, font=note_font, fill=TXT)

    dots(d, i, y=H - 92)
    footer(d, f"{i + 1} / 7 →")
    return img.convert("RGB")


def slide_summary():
    img, d = new_slide()
    d.text((70, 70), "ALL 7 GENERATIONS", font=f(56), fill=TXT)
    d.text((70, 145), "E28 → G90 · 1984 – today", font=f(30, False), fill=DIM)
    y = 240
    cols = [70, 330, 620, 850]
    for cx, head in zip(cols, ["GEN", "YEARS", "POWER", "0–100"]):
        d.text((cx, y), head, font=f(24, False), fill=ACC)
    y += 44
    d.line([70, y, W - 70, y], fill=BLUE, width=3)
    y += 18
    for g in GENS:
        d.text((cols[0], y), g["code"], font=f(40), fill=TXT)
        d.text((cols[1], y + 6), g["years"], font=f(28, False), fill=TXT)
        pw = g["power"] if "–" in g["power"] else str(g["hp"]) + " hp"
        d.text((cols[2], y + 6), pw, font=f(28, True), fill=ACC)
        acc = g["acc"].split(" (")[0]
        d.text((cols[3], y + 6), acc, font=f(28, False), fill=TXT)
        y += 78
        d.line([70, y - 14, W - 70, y - 14], fill=(36, 36, 44), width=2)
    d.text((70, y + 4), "* top speed with M Driver's Package", font=f(22, False), fill=DIM)
    cy = y + 60
    d.rounded_rectangle([70, cy, W - 70, cy + 210], radius=24, fill=CARD, outline=RED, width=3)
    t1 = "WHICH M5 IS YOUR FAVORITE?"
    tw = d.textlength(t1, font=f(44))
    d.text(((W - tw) / 2, cy + 40), t1, font=f(44), fill=TXT)
    t2 = "👇 Comment below 👇"
    tw2 = d.textlength(t2, font=f(36))
    d.text(((W - tw2) / 2, cy + 120), t2, font=f(36), fill=ACC)
    footer(d, "#BMWLegends")
    return img


def render():
    OUT.mkdir(exist_ok=True)
    photos = fetch_all_photos()
    slides = []
    plan = [("01_cover", slide_cover())]
    for i, g in enumerate(GENS):
        plan.append((f"{i + 2:02d}_{g['code'].lower()}", slide_gen(i, g, photos.get(g["code"]))))
    plan.append(("09_summary", slide_summary()))
    for name, img in plan:
        p = OUT / f"{name}.jpg"
        img.save(p, quality=90)
        slides.append(str(p))
    n_photos = sum(1 for v in photos.values() if v)
    print(f"[render] {len(slides)} شرائح ({n_photos}/7 بصور) في {OUT}", flush=True)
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
        print(f"❌ presign بلا url: {str(pr)[:300]}", flush=True)
        sys.exit(1)
    r = requests.put(url, data=raw, headers={"Content-Type": "image/jpeg"}, timeout=120)
    if r.status_code >= 300:
        print(f"❌ PUT: HTTP {r.status_code} — {r.text[:200]}", flush=True)
        sys.exit(1)
    return public


def main():
    slides = render()
    if DRY:
        print("[DRY] معاينة فقط — لم يُنشر شيء", flush=True)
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
                    "نشر الكاروسيل")
    print("✅ نُشر بوستر الأجيال بالصور:", post.get("_id") or post.get("id") or post, flush=True)


if __name__ == "__main__":
    main()
