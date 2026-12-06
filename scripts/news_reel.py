#!/usr/bin/env python3
"""ريل الأخبار الإنجليزي: صور الخبر الأصلية + صوت أمريكي + نشر على bmw.legends10.

يقرأ news_today.txt (تنتجه news_fetch.py) + news_img/ — لا يستخدم أي لقطة محفوظة.
"""
import asyncio
import glob
import json
import os
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

import edge_tts
import imageio_ffmpeg
import time
import requests
from PIL import Image, ImageDraw, ImageFont, ImageFilter

ROOT = Path(__file__).resolve().parent.parent
os.chdir(ROOT)

API = "https://zernio.com" + "/api/v1"
KEY = os.environ.get("ZERNIO_KEY")
DRY = os.environ.get("DRY_RUN", "0") == "1"
TARGET_USER = os.environ.get("TARGET_IG_USER", "bmw.legends10").strip()
MAX_MB = float(os.environ.get("MAX_UPLOAD_MB", "15"))
FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()
TTS_VOICE = "en-US-GuyNeural"
IMG_DIR = Path("news_img")

if not KEY and not DRY:
    sys.exit("ZERNIO_KEY غير مضبوط في Settings > Secrets and variables > Actions")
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
        fail(f"{what}: رد غير JSON — {r.text[:300]}")


print(f"[start-news] dry_run={DRY} target={TARGET_USER} "
      f"utc={datetime.now(timezone.utc).isoformat()}", flush=True)

# ---------- المدخلات ----------
if not Path("news_today.txt").exists():
    fail("news_today.txt مفقود — شغّل news_fetch.py أولاً")
line = Path("news_today.txt").read_text(encoding="utf-8").strip()
parts = [x.strip() for x in line.split("|")]
if len(parts) != 3:
    fail(f"news_today.txt يجب أن يحوي 3 أقسام — وُجد {len(parts)}")
script_text, caption_text, tag_str = parts
tags = [t.strip().lower() for t in tag_str.split(",") if t.strip()]

images = sorted(p for p in glob.glob("news_img/*")
                if p.lower().endswith((".jpg", ".jpeg", ".png", ".webp")))
if len(images) < 2:
    fail(f"صور الخبر <2 ({len(images)}) — ريل الأخبار يحتاج شرائح")
print(f"[input] {len(images)} صور خبر | script {len(script_text.split())} كلمة", flush=True)

sources = []
if Path("news_sources.json").exists():
    try:
        sources = json.loads(Path("news_sources.json").read_text(encoding="utf-8")).get("sources", [])
    except (ValueError, OSError):
        pass
print("[rights] صور أخبار من مصادر مرقّمة: "
      + ", ".join(s.get("site", "?") for s in sources)
      + " — تحذير: توثيق المصدر في news_sources.json (RIGHTS_ENFORCE يمنع غير المعتمد)", flush=True)

# وسوم بعد الوصف (بحد إنستغرام = 5)
_n0 = caption_text.count("#")
_add = []
for _h in ["#BMWLegends"] + ["#" + t for t in tags]:
    if _n0 + len(_add) >= 5 or _h.lower() in caption_text.lower():
        continue
    _add.append(_h)
if _add:
    caption_text += "\n\n" + " ".join(_add)
print(f"[caption] {caption_text}", flush=True)


# ---------- الصوت ----------
async def tts_main():
    for attempt in (1, 2, 3):
        try:
            await edge_tts.Communicate(script_text, TTS_VOICE, rate="-5%").save("voice.mp3")
            return
        except Exception as e:
            if attempt == 3:
                fail(f"edge-tts فشل بعد 3 محاولات: {e}")
            print(f"[tts] محاولة {attempt} فشلت ({e})", flush=True)
            await asyncio.sleep(2)


asyncio.run(tts_main())


def media_dur(path):
    info = subprocess.run([FFMPEG, "-i", path], capture_output=True, text=True).stderr
    m = re.search(r"Duration:\s*(\d+):(\d+):(\d+\.\d+)", info)
    return (int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3))) if m else 0.0


audio_d = media_dur("voice.mp3")
if audio_d <= 1:
    fail("voice.mp3 مدة غير صالحة")
print(f"[tts] الصوت {audio_d:.1f}s", flush=True)

# ---------- تحضير الشرائح ----------
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
if not os.path.exists(FONT):
    alt = sorted(glob.glob("/usr/share/fonts/**/*.ttf", recursive=True))
    if not alt:
        fail("لا يوجد خط ttf")
    FONT = alt[0]

headline = parts[1].split("\n")[1].strip() if len(parts[1].split("\n")) > 1 else "BMW NEWS"
date_s = datetime.now(timezone.utc).strftime("%b %d, %Y")
W, HGT = 1080, 1920

prep_slides = []
for i, ip in enumerate(images):
    try:
        im = Image.open(ip).convert("RGB")
    except Exception as e:
        print(f"[img] تخطّي {ip}: {e}", flush=True)
        continue
    # خلفية: الصورة نفسها مموّهة معتمة
    bg = im.resize((W, HGT), Image.LANCZOS)
    bg = bg.filter(ImageFilter.GaussianBlur(radius=28))
    dark = Image.new("RGB", (W, HGT), (8, 10, 18))
    bg = Image.blend(bg, dark, 0.55)
    # الصورة المركزة في الأعلى
    fw, fh = int(W * 0.96), int(HGT * 0.60)
    fitted = im.copy()
    fitted.thumbnail((fw, fh), Image.LANCZOS)
    x = (W - fitted.width) // 2
    y = int(HGT * 0.16)
    canvas = bg.copy()
    canvas.paste(fitted, (x, y))
    d = ImageDraw.Draw(canvas)
    badge_f = ImageFont.truetype(FONT, 46)
    d.rounded_rectangle((40, 48, 430, 130), radius=18, fill=(200, 16, 46, 255))
    d.text((60, 62), "BMW NEWS", font=badge_f, fill=(255, 255, 255, 255))
    d.text((450, 70), date_s, font=ImageFont.truetype(FONT, 34), fill=(230, 230, 230, 255))
    # العنوان أسفل الشاشة
    hf = 54
    while hf > 30:
        f = ImageFont.truetype(FONT, hf)
        bb = d.textbbox((0, 0), headline, font=f)
        if bb[2] - bb[0] <= W - 100:
            break
        hf -= 4
    bb = d.textbbox((0, 0), headline, font=f)
    tw = bb[2] - bb[0]
    ty = HGT - 300
    d.rounded_rectangle((40, ty - 30, W - 40, ty + 190), radius=22, fill=(0, 15, 35, 230))
    d.text(((W - tw) // 2, ty), headline, font=f, fill=(255, 220, 60, 255))
    out = f"slide_{i}.jpg"
    canvas.save(out, quality=86)
    prep_slides.append(out)

if len(prep_slides) < 2:
    fail(f"شرائح مجهزة <2 ({len(prep_slides)})")
print(f"[slides] {len(prep_slides)} شريحة مجهزة", flush=True)

# ---------- فيديو الشرائح (ثابت + تلاشي) ----------
per = max(3.5, min(9.0, audio_d / len(prep_slides)))
seg_files = []
for i, s in enumerate(prep_slides):
    seg = f"seg_{i}.mp4"
    vf = (f"scale={W}:{HGT}:force_original_aspect_ratio=increase,crop={W}:{HGT},"
          f"fade=t=in:st=0:d=0.35,fade=t=out:st={per - 0.35:.2f}:d=0.35,setsar=1")
    r = subprocess.run([FFMPEG, "-y", "-loop", "1", "-framerate", "30", "-t", f"{per:.2f}",
                        "-i", s, "-vf", vf, "-c:v", "libx264", "-preset", "fast",
                        "-crf", "23", "-pix_fmt", "yuv420p", seg],
                       capture_output=True, text=True)
    if r.returncode != 0:
        fail(f"ffmpeg شريحة {i} فشل — {r.stderr[-300:]}")
    seg_files.append(seg)

# دورة إضافية إن كان الصوت أطول
total = per * len(seg_files)
while total + per < audio_d + 1:
    for s in prep_slides:
        seg_files.append(None)  # نعلم لاحقاً بالتكرار
    total = per * len(prep_slides) + total
    break

with open("list.txt", "w") as fh:
    reps = int(audio_d // (per * len(prep_slides))) + 1
    for _ in range(reps):
        for s in prep_slides:
            seg = f"loop_{abs(hash(s)) % 99999}.mp4"
            if not Path(seg).exists():
                vf = (f"scale={W}:{HGT}:force_original_aspect_ratio=increase,crop={W}:{HGT},"
                      f"fade=t=in:st=0:d=0.35,fade=t=out:st={per - 0.35:.2f}:d=0.35,setsar=1")
                r = subprocess.run([FFMPEG, "-y", "-loop", "1", "-framerate", "30",
                                    "-t", f"{per:.2f}", "-i", s, "-vf", vf,
                                    "-c:v", "libx264", "-preset", "fast", "-crf", "23",
                                    "-pix_fmt", "yuv420p", seg],
                                   capture_output=True, text=True)
                if r.returncode != 0:
                    fail(f"ffmpeg loop فشل — {r.stderr[-300:]}")
            fh.write(f"file '{seg}'\n")

r = subprocess.run([FFMPEG, "-y", "-f", "concat", "-safe", "0", "-i", "list.txt",
                    "-c", "copy", "base_vid.mp4"], capture_output=True, text=True)
if r.returncode != 0:
    fail(f"concat فشل — {r.stderr[-300:]}")

bd = media_dur("base_vid.mp4")


def render_final(kbps):
    cmd = [FFMPEG, "-y", "-i", "base_vid.mp4", "-i", "voice.mp3",
           "-map", "0:v", "-map", "1:a", "-c:v", "libx264", "-preset", "fast",
           "-b:v", f"{kbps}k", "-maxrate", f"{int(kbps * 1.3)}k",
           "-bufsize", f"{int(kbps * 2)}k", "-pix_fmt", "yuv420p",
           "-c:a", "aac", "-b:a", "96k", "-shortest", "reel.mp4"]
    rr = subprocess.run(cmd, capture_output=True, text=True)
    if rr.returncode != 0:
        fail(f"دمج reel.mp4 فشل — {rr.stderr[-500:]}")
    return Path("reel.mp4").stat().st_size


out_s = min(bd, audio_d)
kb0 = max(300, min(2500, int(MAX_MB * 8192 / max(out_s, 1.0) - 96)))
size = render_final(kb0)
print(f"[ok] reel.mp4 ({size // 1048576}MB — {kb0}k — {out_s:.1f}s)", flush=True)

# ---------- منع التكرار ----------
def already_published():
    try:
        r = requests.get(API + "/posts", headers=H, params={"limit": 50}, timeout=30)
        if r.status_code >= 300:
            return False
        d = r.json()
        posts = d.get("posts", d) if isinstance(d, dict) else d
        base = parts[1].strip()
        return any(base and base in str(p.get("content") or "") for p in posts
                   if isinstance(p, dict))
    except requests.RequestException:
        return False


if KEY and not DRY and already_published():
    print("[skip] خبر منشور مسبقاً — تخطّي", flush=True)
    sys.exit(0)

if DRY:
    print("[DRY] تم البناء — لن يُنشر. الوصف:", flush=True)
    print(caption_text, flush=True)
    sys.exit(0)

# ---------- النشر ----------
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
    fail("لا يوجد حساب إنستغرام")

up_r = None
for _i, _target in enumerate((MAX_MB, MAX_MB / 2, MAX_MB / 4)):
    if _i > 0:
        kb = max(300, min(2500, int(_target * 8192 / max(out_s, 1.0) - 96)))
        size = render_final(kb)
        print(f"[encode] {kb}k → {size // 1048576}MB (هدف {_target}MB)", flush=True)
    with open("reel.mp4", "rb") as fh:
        up_r = requests.post(API + "/media", headers=H,
                             files={"files": ("reel.mp4", fh, "video/mp4")}, timeout=180)
    if up_r.status_code == 413:
        print(f"[upload] 413 ({size // 1048576}MB) — أصغّر وأعيد", flush=True)
        continue
    break
else:
    fail("413 بعد 3 محاولات")
if up_r.status_code >= 300:
    fail(f"رفع: HTTP {up_r.status_code} — {up_r.text[:300]}")
up = up_r.json()
files = up.get("files") or up.get("media") or []
first = next((c for c in (files if isinstance(files, list) else [files])
              if isinstance(c, dict) and "url" in c), None)
if not first:
    fail(f"رد /media بلا url: {str(up)[:300]}")

body = {
    "content": caption_text,
    "mediaItems": [{"type": "video", "url": first["url"]}],
    "platforms": [{"platform": "instagram", "accountId": ig_id,
                   "platformSpecificData": {"contentType": "reels"}}],
    "publishNow": True,
}
post = api_call(lambda: requests.post(API + "/posts", headers=H, json=body, timeout=120), "نشر /posts")
print("✅ نُشر ريل الأخبار:", post.get("_id") or post.get("id") or post, flush=True)
