#!/usr/bin/env python3
"""جلب أخبار BMW من 10 مصادر RSS والتحقق متعدد المصادر.

- يقرأ آخر 36 ساعة، يجمّع التكرارات عبر المصادر (عنوان متقارب = خبر واحد)
- يتطلب مصدرين مستقلين على الأقل لاعتبار الخبر "متحققاً"
- ينزّل صور الخبر الأصلية (og:image) إلى news_img/ — لا صور من المكتبة المحفوظة
- يكتب news_today.txt (سطر واحد: script|caption|tags) + news_sources.json
- الخروج: 0 = جاهز · 2 = لا خبر متحقق اليوم (تخطٍّ أخضر) · 1 = خطأ
"""
import html
import json
import re
import sys
import time
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from pathlib import Path

SOURCES = {
    "BMW Blog": "https://feeds.feedburner.com/Bmwblog",
    "Carscoops": "https://www.carscoops.com/feed/",
    "CarBuzz": "https://carbuzz.com/feed",
    "BimmerLife": "https://www.bimmerlife.com/feed/",
    "TheTruthAboutCars": "https://www.thetruthaboutcars.com/feed/",
    "SlashGear": "https://www.slashgear.com/feed/",
    "Motorious": "https://www.motorious.com/feed/",
    "ZeroTo60": "https://www.zeroto60times.com/feed/",
    "The Drive": "https://www.thedrive.com/rss/",
    "Motor1": "https://www.motor1.com/rss/",
}
GN_URL = ("https://news.google.com/rss/search?q=BMW+when:2d"
          "&hl=en-US&gl=US&ceid=US:en")
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"}
WINDOW_H = 36
IMG_DIR = Path("news_img")

STOP = set("""a an the and or of to in on for with at by from as is are was were be been
that this these those it its his her their our your not no but if then than what which who whom
when where why how can could would should will shall may might must have has had do does did
about into over under after before more most new just more you we they he she i""".split())


IG_SOURCES = {"BMW": "https://www.instagram.com/bmw/"}
IG_UA = {"User-Agent": ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                        "(KHTML, like Gecko) Chrome/124.0 Safari/537.36"),
         "Accept-Language": "en-US,en;q=0.9"}


def fetch_instagram():
    """حسابات إنستغرام كمصدر أخبار — أفضلية: إن حجب (429) يتخطّى بلا كسر."""
    items = []
    now = datetime.now(timezone.utc)
    for name, url in IG_SOURCES.items():
        n = 0
        try:
            req = urllib.request.Request(url, headers=IG_UA)
            with urllib.request.urlopen(req, timeout=15) as r:
                raw = r.read()
        except Exception as e:
            print(f"[ig] {name} محجوب/فشل ({e}) — تخطي المصدر الأفضلية", flush=True)
            continue
        ids, seen = [], set()
        for m in re.finditer(rb"/p/([A-Za-z0-9_-]{8,})", raw):
            pid = m.group(1).decode()
            if pid not in seen:
                seen.add(pid)
                ids.append(pid)
        for pid in ids[:3]:
            plink = f"https://www.instagram.com/p/{pid}/"
            try:
                req = urllib.request.Request(plink, headers=IG_UA)
                with urllib.request.urlopen(req, timeout=15) as r:
                    praw = r.read()
            except Exception:
                continue
            tm = (re.search(rb'property="og:title" content="([^"]+)"', praw) or
                  re.search(rb'content="([^"]+)" property="og:title"', praw))
            if not tm:
                continue
            title = html.unescape(tm.group(1).decode("utf-8", "ignore"))
            dm = (re.search(rb'property="og:description" content="([^"]*)"', praw) or
                  re.search(rb'content="([^"]*)" property="og:description"', praw))
            desc = html.unescape(dm.group(1).decode("utf-8", "ignore")) if dm else ""
            items.append({"source": f"{name} IG", "title": title, "link": plink,
                          "desc": desc, "date": now})
            n += 1
        print(f"[ig] {name}: {n} منشور", flush=True)
    return items


def _get(url, timeout=15):
    req = urllib.request.Request(url, headers={**UA,
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "en-US,en;q=0.9"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        data = r.read()
    if data[:2] == b"\x1f\x8b":
        import gzip
        data = gzip.decompress(data)
    return data


def _strip_html(text):
    text = re.sub(r"<[^>]+>", " ", text or "")
    text = re.sub(r"&[a-z]+;|&#\d+;", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def _parse_date(s):
    if not s:
        return None
    s = s.strip()
    for fmt in ("%a, %d %b %Y %H:%M:%S %z", "%a, %d %b %Y %H:%M:%S GMT",
                "%Y-%m-%dT%H:%M:%S%z", "%Y-%m-%dT%H:%M:%SZ"):
        try:
            return datetime.strptime(s, fmt).replace(tzinfo=timezone.utc) if fmt.endswith("Z") and s.endswith("Z") is False else datetime.strptime(s, fmt)
        except ValueError:
            continue
    try:  # RFC 3339 مع فرق
        dt = datetime.fromisoformat(s.replace("Z", "+00:00"))
        return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
    except ValueError:
        return None


def _aware(dt):
    return dt.replace(tzinfo=timezone.utc) if dt and dt.tzinfo is None else dt


def fetch_feed(name, url):
    items = []
    try:
        raw = _get(url)
    except Exception as e:
        print(f"[feed] {name} فشل: {e}", flush=True)
        return items
    raw = re.sub(rb"[\x00-\x08\x0b\x0c\x0e-\x1f]", b" ", raw)
    try:
        root = ET.fromstring(raw)
    except ET.ParseError as e:
        print(f"[feed] {name} XML خطأ ({e}) — محاولة regex", flush=True)
        for block in re.findall(rb"<item[\s>].*?</item>|<entry[\s>].*?</entry>",
                                raw, re.S | re.I):
            b = block.decode("utf-8", "ignore")
            title_m = re.search(r"<title[^>]*>(?:<!\[CDATA\[)?(.*?)(?:\]\]>)?</title>", b, re.S | re.I)
            link_m = re.search(r'<link[^>]*href=["\']([^"\']+)["\']|<link[^>]*>(.*?)</link>', b, re.S | re.I)
            if not title_m or not link_m:
                continue
            title = _strip_html(title_m.group(1))
            link = (link_m.group(1) or link_m.group(2) or "").strip()
            desc_m = re.search(r"<description[^>]*>(?:<!\[CDATA\[)?(.*?)(?:\]\]>)?</description>", b, re.S | re.I)
            date_m = re.search(r"<pubDate[^>]*>(.*?)</pubDate>|<published[^>]*>(.*?)</published>", b, re.S | re.I)
            date_s = ((date_m.group(1) or date_m.group(2)) if date_m else "") or ""
            if title and link:
                items.append({"source": name, "title": title, "link": link,
                              "desc": _strip_html(desc_m.group(1) if desc_m else ""),
                              "date": _parse_date(date_s.strip())})
        print(f"[feed] {name} regex: {len(items)} عنصر", flush=True)
        return items
    ns = {"atom": "http://www.w3.org/2005/Atom"}
    for it in root.iter():
        tag = it.tag.split("}")[-1]
        if tag not in ("item", "entry"):
            continue
        title = link = desc = date_s = ""
        for ch in it:
            ct = ch.tag.split("}")[-1]
            if ct == "title":
                title = (ch.text or "").strip()
            elif ct == "link":
                link = (ch.get("href") or ch.text or "").strip()
            elif ct in ("description", "summary", "content"):
                desc = _strip_html(ch.text or "")
            elif ct in ("published", "updated", "pubDate"):
                date_s = (ch.text or "").strip()
        if title and link:
            items.append({"source": name, "title": title, "link": link,
                          "desc": desc, "date": _parse_date(date_s)})
    print(f"[feed] {name}: {len(items)} عنصر", flush=True)
    return items


def fetch_google_news():
    """Google News: نفس الخبر بعناوين ناشرين متعددين = طبقة تحقق إضافية."""
    items = []
    try:
        raw = _get(GN_URL)
    except Exception as e:
        print(f"[gn] فشل: {e}", flush=True)
        return items
    raw = re.sub(rb"[\x00-\x08\x0b\x0c\x0e-\x1f]", b" ", raw)
    try:
        root = ET.fromstring(raw)
    except ET.ParseError as e:
        print(f"[gn] XML: {e}", flush=True)
        return items
    for it in root.iter():
        if it.tag.split("}")[-1] != "item":
            continue
        title = link = date_s = ""
        for ch in it:
            ct = ch.tag.split("}")[-1]
            if ct == "title":
                title = (ch.text or "").strip()
            elif ct == "link":
                link = (ch.text or "").strip()
            elif ct in ("pubDate", "published"):
                date_s = (ch.text or "").strip()
        if not title or " - " not in title or link.startswith("https://news.google.com/search"):
            continue
        headline, _, publisher = title.rpartition(" - ")
        headline, publisher = headline.strip(), publisher.strip()
        if not headline or publisher.lower() in ("google news",):
            continue
        items.append({"source": publisher, "title": headline, "link": link,
                      "desc": "", "date": _aware(_parse_date(date_s))})
    print(f"[gn] {len(items)} عنصر من ناشرين", flush=True)
    return items


def relevant(item):
    blob = f"{item['title']} {item['desc'][:300]}".lower()
    return any(k in blob for k in ("bmw", "bimmer", "munich"))


def tokens(item):
    # العنوان فقط: الوصف يخفّض نسبة التقارب بين نفس الخبر عبر ناشرين
    words = re.findall(r"[a-z0-9]+", item["title"].lower())
    return {w for w in words if w not in STOP and len(w) > 2}


def pub_key(name):
    return re.sub(r"[^a-z0-9]", "", (name or "").lower())


def codes(tk):
    """رموز موديلات نادرة: i3، m5، e46، x5... — قوية لربط نفس الخبر."""
    return {w for w in tk if re.fullmatch(r"[a-z]?\d{1,4}[a-z]?|[a-z]\d{1,2}", w)}


def cluster(items):
    """تجميع العناوين المتقاربة من مصادر مختلفة = نفس الخبر."""
    clusters = []
    for it in items:
        tk = tokens(it)
        if not tk:
            continue
        placed = False
        for c in clusters:
            overlap = tk & c["tokens"]
            base = tk | c["tokens"]
            shared_codes = codes(tk) & codes(c["tokens"])
            ratio = (len(overlap) / len(base)) if base else 0
            if (base and ratio >= 0.30) or (shared_codes and ratio >= 0.18):
                c["tokens"] = tk | c["tokens"]
                c["items"].append(it)
                c["sources"].add(pub_key(it["source"]))
                c["src_display"][pub_key(it["source"])] = it["source"]
                placed = True
                break
        if not placed:
            clusters.append({"tokens": tk, "items": [it],
                             "sources": {pub_key(it["source"])},
                             "src_display": {pub_key(it["source"]): it["source"]}})
    return clusters


def og_image(url):
    try:
        html = _get(url, timeout=15).decode("utf-8", "ignore")
    except Exception:
        return None
    m = re.search(r'<meta[^>]+property=["\']og:image["\'] content=["\']([^"\']+)', html)
    if not m:
        m = re.search(r'<meta[^>]+content=["\']([^"\']+)["\'][^>]+property=["\']og:image', html)
    return m.group(1) if m else None


def download_images(cluster_items, want=5):
    # مقالات مباشرة أولاً، ثم صور Google News (ذاكرة Google لصورة المقال الأصلية)
    cluster_items = sorted(cluster_items, key=lambda i: "news.google.com" in i["link"])
    IMG_DIR.mkdir(exist_ok=True)
    for old in IMG_DIR.glob("*"):
        old.unlink()
    urls, got = [], 0
    for it in cluster_items:
        if got >= want:
            break
        img = og_image(it["link"])
        if not img or img in urls:
            continue
        try:
            data = _get(img, timeout=20)
        except Exception:
            continue
        if len(data) < 40_000:
            continue
        ext = ".jpg" if b"JFIF" in data[:64] or data[:2] == b"\xff\xd8" else (
            ".png" if data[:4] == b"\x89PNG" else ".jpg")
        dest = IMG_DIR / f"news_{got}{ext}"
        dest.write_bytes(data)
        urls.append(img)
        got += 1
    return urls


def build_outputs(cluster, when):
    items = cluster["items"]
    sources = sorted(cluster["src_display"].values(), key=str.lower)
    # العنوان الأقصر بين العناوين المشتركة (أنظف صياغة)
    headline = min((i["title"] for i in items), key=len).strip()
    headline = re.sub(r"\s+", " ", headline)
    lead = max((i for i in items if i["desc"]), key=lambda i: len(i["desc"]),
               default={"desc": ""})
    detail = lead["desc"]
    # أول جملة مفيدة كتفصيل
    sent = re.split(r"(?<=[.!?])\s+", detail)
    snippet = next((s for s in sent if 40 <= len(s) <= 220), detail[:200]).strip()
    n = len(sources)
    names = ", ".join(sources[:4])  # مفاتيح صغيرة مقروءة
    h = abs(hash(headline)) % 3
    questions = ["Is this BMW's smartest move yet?",
                 "Does this change anything for you?",
                 "Would you bet on this future?"]
    q = questions[h]
    script = (f"Breaking: {headline}. {snippet} "
              f"This story is confirmed across {n} outlets, including {names}. "
              f"{q} Tell us below.")
    date_s = when.strftime("%b %d")
    caption = (f"BMW NEWS — {date_s}\n\n{headline}\n\n"
               f"✅ Verified across {n} outlets: {names}\n\n"
               f"💬 {q}\n\n")
    print(f"[news] HEADLINE: {headline}", flush=True)
    print(f"[news] VERIFIED by {n}: {sources}", flush=True)
    return script, caption, "bmw,bmwnews,carnews"


def main():
    when = datetime.now(timezone.utc)
    cutoff = when - timedelta(hours=WINDOW_H)
    all_items = []
    for name, url in SOURCES.items():
        for it in fetch_feed(name, url):
            it["date"] = _aware(it["date"])
            if it["date"] and it["date"] < cutoff:
                continue
            if relevant(it):
                all_items.append(it)
    gn_items = [i for i in fetch_google_news()
                if (not i["date"] or i["date"] >= cutoff)]
    all_items.extend(gn_items)
    ig_items = [i for i in fetch_instagram() if relevant(i)]
    all_items.extend(ig_items)
    print(f"[news] {len(all_items)} عنصر متعلق بـBMW خلال {WINDOW_H}س "
          f"(بما فيها GN: {len(gn_items)})", flush=True)
    if len(all_items) < 4:
        print("[news] لا يكفي للتحقق — تخطٍّ اليوم", flush=True)
        sys.exit(2)

    clusters = cluster(all_items)
    # ترتيب: مصادر أكثر ثم حداثة
    clusters.sort(key=lambda c: (len(c["sources"]),
                                 max((_aware(i["date"]) or cutoff for i in c["items"]))),
                  reverse=True)
    chosen, imgs = None, []
    for c in clusters:
        if len(c["sources"]) < 2:
            continue
        imgs = download_images(c["items"])
        if len(imgs) >= 2:
            chosen = c
            break
        print(f"[news] تجمع {len(c['sources'])} مصادر لكن صوره <2 — التالي", flush=True)
    if not chosen:
        print("[news] لا خبر متحقق بصور كافية اليوم — تخطٍّ", flush=True)
        sys.exit(2)

    script, caption, tags = build_outputs(chosen, when)
    line = f"{script}|{caption.strip()}|{tags}"
    assert line.count("|") == 2
    Path("news_today.txt").write_text(line + "\n", encoding="utf-8")
    Path("news_sources.json").write_text(json.dumps({
        "headline": min((i["title"] for i in chosen["items"]), key=len),
        "sources": [dict(site=disp, url=next(i["link"] for i in chosen["items"]
                                              if pub_key(i["source"]) == key))
                    for key, disp in sorted(chosen["src_display"].items())],
        "images": [str(p) for p in sorted(IMG_DIR.glob('*'))],
        "fetched_at": when.isoformat(),
    }, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[news] جاهز: {len(chosen['sources'])} مصادر، {len(list(IMG_DIR.glob('*')))} صور", flush=True)


if __name__ == "__main__":
    main()
