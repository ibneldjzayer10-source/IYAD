#!/usr/bin/env python3
"""ستوري يومية تعلن آخر ريل منشور — تجلب جمهور المتابعين إلى الريل.

 env: ZERNIO_KEY, ZERNIO_ACCOUNT_ID, HANDLE, LANG(ar|en)
يجلب آخر منشور بالفيديو من Zernio → يرسم بطاقة1080×1920 → ينشر Story.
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
ACC = os.environ.get("ZERNIO_ACCOUNT_ID", "").strip()
HANDLE = os.environ.get("HANDLE", "").strip()
LANG = os.environ.get("LANG", "en").strip().lower()
DRY = os.environ.get("DRY_RUN", "0") == "1"
OUT = ROOT / "story_img"
W, H = 1080, 1920

if not KEY and not DRY:
    sys.exit("ZERNIO_KEY غير مضبوط")
if not ACC:
    sys.exit("ZERNIO_ACCOUNT_ID مطلوب")
Hd = {"Authorization": f"Bearer {KEY}"} if KEY else {}

BG = (10, 10, 13)
BLUE = (0, 102, 177)
NAVY = (15, 47, 95)
RED = (227, 6, 19)
GOLD = (255, 220, 60)
TXT = (245, 245, 247)
DIM = (150, 150, 162)
FB = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
FR = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"


def f(size, bold=True):
    return ImageFont.truetype(FB if bold else FR, size)


def wrap(d, text, font, maxw):
    words, lines, cur = text.split(), [], ""
    for w in words:
        t = (cur + " " + w).strip()
        if d.textlength(t, font=font) <= maxw:
            cur = t
        else:
            if cur:
                lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


def fetch_latest_reel():
    r = requests.get(API + "/posts", headers=Hd, params={"accountId": ACC, "limit": 30},
                    timeout=40)
    if r.status_code >= 300:
        if DRY:
            print("[DRY] جلب فاشل — رسم بديل للمعاينة", flush=True)
            return {"content": "BMW Legends — Episode 49: The BMW they said would never age\n"
                               "40 years of Bangle design that still stops traffic. Would you daily it?"}
        print(f"❌ /posts {r.status_code} {r.text[:200]}", flush=True)
        sys.exit(1)
    data = r.json()
    posts = data.get("posts", data) if isinstance(data, dict) else data
    posts = [p for p in posts if isinstance(p, dict)]
    # الأحدث أولاً المُنشور ذو فيديو
    posts.sort(key=lambda p: str(p.get("createdAt") or ""), reverse=True)
    for p in posts:
        if str(p.get("status") or "") not in ("published", "publishing", ""):
            continue
        medias = p.get("mediaItems") or []
        if any(m.get("type") == "video" for m in medias if isinstance(m, dict)):
            return p
    return posts[0] if posts else None


def render(post):
    content = str((post or {}).get("content") or "").strip()
    lines = [l for l in content.split("\n") if l.strip()]
    title = lines[0][:70] if lines else ("BMW Legends" if LANG == "en" else "أساطير BMW")
    sub = (lines[1][:90] if len(lines) > 1 else "")
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    for i, c in enumerate((BLUE, NAVY, RED)):
        d.rectangle([i * 16, 0, i * 16 + 15, H], fill=c)

    head = "NEW EPISODE" if LANG == "en" else "حلقة جديدة"
    d.text((90, 260), "▶", font=f(90), fill=GOLD)
    d.text((90, 400), head, font=f(72), fill=GOLD)
    tl = wrap(d, title, f(58), W - 180)
    y = 520
    for ln in tl[:4]:
        d.text((90, y), ln, font=f(58), fill=TXT)
        y += 84
    if sub:
        y += 30
        for ln in wrap(d, sub, f(36, False), W - 180)[:3]:
            d.text((90, y), ln, font=f(36, False), fill=DIM)
            y += 54
    foot = "Watch now 👇" if LANG == "en" else "شاهد الآن 👇"
    fw = d.textlength(foot, font=f(44))
    d.text(((W - fw) / 2, H - 320), foot, font=f(44), fill=GOLD)
    hw = d.textlength(HANDLE, font=f(34, False))
    d.text(((W - hw) / 2, H - 220), HANDLE, font=f(34, False), fill=DIM)

    OUT.mkdir(exist_ok=True)
    path = OUT / "story.jpg"
    img.save(path, quality=90)
    print(f"[story] {path} — {title[:60]}", flush=True)
    return path, title


def main():
    post = fetch_latest_reel()
    path, title = render(post)
    caption = (f"▶️ {title}\n{HANDLE}" if LANG == "en"
               else f"▶️ {title}\n{HANDLE}")
    if DRY:
        print("[DRY] لم يُنشر", flush=True)
        print(caption, flush=True)
        sys.exit(0)
    raw = path.read_bytes()
    pr = requests.post(API + "/media/presign", headers=Hd, timeout=60,
                       json={"filename": "story.jpg", "contentType": "image/jpeg",
                             "size": len(raw)})
    if pr.status_code >= 300:
        print(f"❌ presign {pr.status_code} {pr.text[:200]}", flush=True)
        sys.exit(1)
    pu = pr.json()
    put = requests.put(pu["uploadUrl"], data=raw,
                       headers={"Content-Type": "image/jpeg"}, timeout=120)
    if put.status_code >= 300:
        print(f"❌ PUT {put.status_code}", flush=True)
        sys.exit(1)
    body = {
        "content": caption,
        "mediaItems": [{"type": "image", "url": pu["publicUrl"]}],
        "platforms": [{"platform": "instagram", "accountId": ACC,
                       "platformSpecificData": {"contentType": "stories"}}],
        "publishNow": True,
    }
    r = requests.post(API + "/posts", headers=Hd, json=body, timeout=180)
    if r.status_code >= 300:
        print(f"❌ story {r.status_code} {r.text[:400]}", flush=True)
        sys.exit(1)
    print("✅ نُشرت الستوري:", (r.json().get("post") or {}).get("_id") or "?", flush=True)


if __name__ == "__main__":
    main()
