#!/usr/bin/env python3
"""بوستر إنفوغرافيك: كل أجيال BMW M5 من E28 إلى G90 بمواصفات كاملة.

يُنشئ9 شرائح1080×1350 (غلاف +7 أجيال + جدول مقارنة).
DRY_RUN=1 → معاينة فقط. بدونه → يرفع وينشر كاروسيل على حساب EN.
المواصفات مُتحقَّق منها من bmw-m.com + Wikipedia (نوفمبر2026).
"""
import os
import sys
from pathlib import Path

import requests
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
os.chdir(ROOT)

API = "https://zernio.com" + "/api/v1"
KEY = os.environ.get("ZERNIO_KEY")
DRY = os.environ.get("DRY_RUN", "0") == "1"
TARGET_USER = os.environ.get("TARGET_IG_USER", "bmw.legends10").strip()
OUT = ROOT / "lineage_img"
W, H = 1080, 1350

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
         note="First V8 M5 · double VANOS · built on the normal production line."),
    dict(code="E60", gen="4TH GENERATION", years="2005–2010",
         engine="S85 · 5.0 L V10", power="507 hp", hp=507,
         torque="520 Nm", acc="4.7 s", vmax="250 km/h",
         gearbox="7-speed SMG III", drive="Rear-wheel",
         built="20,589 built",
         note="First production V10 sedan — engine blocks from BMW's F1 program."),
    dict(code="F10", gen="5TH GENERATION", years="2011–2016",
         engine="S63 · 4.4 L TT V8", power="560 hp", hp=560,
         torque="680 Nm", acc="4.3 s", vmax="305 km/h *",
         gearbox="7-speed M DCT", drive="Rear-wheel",
         built="19,533 built",
         note="First turbocharged M5 — and the last rear-wheel-drive F10 era."),
    dict(code="F90", gen="6TH GENERATION", years="2017–2023",
         engine="S63 · 4.4 L TT V8", power="600 – 627 hp", hp=627,
         torque="750 Nm", acc="3.4 s (Comp 3.3)", vmax="305 km/h *",
         gearbox="8-speed automatic", drive="M xDrive AWD",
         built="Competition · CS",
         note="First AWD M5 — M xDrive with a dedicated2WD mode."),
    dict(code="G90", gen="7TH GENERATION", years="2024 –",
         engine="S68 · 4.4 L TT V8 PHEV", power="727 hp", hp=727,
         torque="1,000 Nm", acc="3.5 s", vmax="305 km/h *",
         gearbox="8-speed automatic", drive="M xDrive AWD",
         built="Plug-in hybrid",
         note="Most powerful M5 ever — ~69 km of silent electric range."),
]
assert [g["hp"] for g in GENS] == sorted(g["hp"] for g in GENS), "قوة تصاعدية"

CAPTION = (
    "BMW M5 — every generation, from the first to the last ⬇️\n\n"
    "E28 → G90 in numbers:286 hp →727 hp across four decades. Swipe through "
    "every M5 with full specs — engine, power, torque,0–100, top speed, "
    "gearbox, drive and how many were built.\n\n"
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


def new_slide():
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    # شريط M عمودي يسار
    for i, c in enumerate((BLUE, NAVY, RED)):
        d.rectangle([i * 12, 0, i * 12 + 11, H], fill=c)
    return img, d


def footer(d, right_text):
    d.text((60, H - 56), "@bmw.legends10", font=f(26, False), fill=DIM)
    w = d.textlength(right_text, font=f(26, True))
    d.text((W - 60 - w, H - 56), right_text, font=f(26, True), fill=ACC)


def dots(d, active):
    n = len(GENS)
    total = n * 26
    x0 = (W - total) // 2
    for i in range(n):
        c = ACC if i == active else (60, 60, 68)
        d.ellipse([x0 + i * 26, H - 50, x0 + i * 26 + 14, H - 36], fill=c)


def slide_cover():
    img, d = new_slide()
    d.text((70, 80), "BMW LEGENDS · SPEC SHEET", font=f(30), fill=ACC)
    d.text((70, 130), "BMW M5", font=f(150), fill=TXT)
    d.text((70, 300), "EVERY GENERATION", font=f(56), fill=TXT)
    d.text((70, 375), "E28 → G90 ·1984 – today", font=f(36, False), fill=DIM)
    # مخطط القوة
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
        yr = g["years"].replace("–", "\n").replace(" –", "\n")
        lines = yr.split("\n")
        for j, ln in enumerate(lines[:2]):
            yw = d.textlength(ln, font=f(20, False))
            d.text((x + (bar_w - yw) / 2, y_base + 56 + j * 24), ln, font=f(20, False), fill=DIM)
    d.text((70, 460), "MAX OUTPUT (hp)", font=f(26, False), fill=DIM)
    footer(d, "Swipe for full specs →")
    return img


def slide_gen(i, g):
    img, d = new_slide()
    d.text((70, 70), f"GEN {i + 1} /7 · {g['gen']}", font=f(28), fill=ACC)
    # شريط السنوات
    yp = f(32)
    pw = d.textlength(g["years"], font=yp) + 44
    d.rounded_rectangle([W - 70 - pw, 60, W - 70, 112], radius=26, outline=BLUE, width=3)
    d.text((W - 70 - pw + 22, 71), g["years"], font=yp, fill=TXT)
    d.text((70, 130), g["code"], font=f(150), fill=TXT)
    # البطل: القوة
    d.text((70, 320), g["power"], font=f(76), fill=ACC)
    d.text((70, 415), "MAX OUTPUT", font=f(26, False), fill=DIM)
    # شبكة المواصفات
    rows = [("ENGINE", g["engine"]), ("TORQUE", g["torque"]),
            ("0 –100 KM/H", g["acc"]), ("TOP SPEED", g["vmax"]),
            ("GEARBOX", g["gearbox"]), ("DRIVE", g["drive"]),
            ("PRODUCTION", g["built"])]
    y = 490
    for lab, val in rows:
        d.text((70, y), lab, font=f(24, False), fill=DIM)
        vf = f(34)
        # محاذاة القيمة يميناً
        vw = d.textlength(val, font=vf)
        if vw > 560:  # قيم طويلة — بخط أصغر
            vf = f(27)
            vw = d.textlength(val, font=vf)
        d.text((W - 70 - vw, y - 6), val, font=vf, fill=TXT)
        d.line([70, y + 52, W - 70, y + 52], fill=(40, 40, 48), width=2)
        y += 74
    # صندوق الملاحظة
    note_font = f(30, False)
    nl = wrap(d, g["note"], note_font, W - 180)
    box_h = 46 + len(nl) * 40
    d.rounded_rectangle([70, y + 18, W - 70, y + 18 + box_h], radius=18, fill=CARD)
    for j, ln in enumerate(nl):
        d.text((100, y + 42 + j * 40), ln, font=note_font, fill=TXT)
    # شريط القوة
    by = H - 150
    d.rounded_rectangle([70, by, W - 70, by + 22], radius=11, fill=(36, 36, 44))
    fill_w = int((W - 140) * g["hp"] / GENS[-1]["hp"])
    color = RED if i == len(GENS) - 1 else BLUE
    d.rounded_rectangle([70, by, 70 + fill_w, by + 22], radius=11, fill=color)
    lab = f"{g['hp']} /727 hp"
    lw = d.textlength(lab, font=f(26))
    d.text((W - 70 - lw, by + 34), lab, font=f(26), fill=DIM)
    dots(d, i)
    footer(d, f"{i + 1} /7 →")
    return img


def slide_summary():
    img, d = new_slide()
    d.text((70, 70), "ALL7 GENERATIONS", font=f(56), fill=TXT)
    d.text((70, 145), "E28 → G90 ·1984 – today", font=f(30, False), fill=DIM)
    # رأس الجدول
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
        pw = str(g["hp"]) + " hp" if "–" not in g["power"] else g["power"].replace(" hp", "") + " hp"
        d.text((cols[2], y + 6), pw, font=f(28, True), fill=ACC)
        acc = g["acc"].split(" (")[0]
        d.text((cols[3], y + 6), acc, font=f(28, False), fill=TXT)
        y += 78
        d.line([70, y - 14, W - 70, y - 14], fill=(36, 36, 44), width=2)
    d.text((70, y + 4), "* top speed with M Driver's Package", font=f(22, False), fill=DIM)
    # CTA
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
    slides = []
    plan = [("01_cover", slide_cover())]
    for i, g in enumerate(GENS):
        plan.append((f"{i + 2:02d}_{g['code'].lower()}", slide_gen(i, g)))
    plan.append(("09_summary", slide_summary()))
    for name, img in plan:
        p = OUT / f"{name}.jpg"
        img.save(p, quality=90)
        slides.append(str(p))
    print(f"[render] {len(slides)} شرائح في {OUT}", flush=True)
    return slides


def api_call(fn, what):
    try:
        r = fn()
    except requests.RequestException as e:
        print(f"❌ {what}: {e}", flush=True)
        sys.exit(1)
    if r.status_code >= 300:
        print(f"❌ {what}: HTTP {r.status_code} — {r.text[:300]}", flush=True)
        sys.exit(1)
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
    print("✅ نُشر بوستر الأجيال:", post.get("_id") or post.get("id") or post, flush=True)


if __name__ == "__main__":
    main()
