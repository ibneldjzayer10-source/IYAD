#!/usr/bin/env python3
"""محرك النمو: يكتشف أحدث منشورات الصفوف الكبيرة BMW ثم يُعجب ويعلّق بحسابينا.

مصادر الاكتشاف (بلا Facebook Login): صفحات imginn العامة + بحث DuckDuckGo كبديل.
الأفعال عبر Zernio: POST /inbox/posts/{nativeId}/like و /inbox/comments/{nativeId}
(كلاهما يقبل معرّف إنستغرام المباشر — موثّق في openapi).

env: ZERNIO_KEY (اختياري في DRY_RUN=1), DRY_RUN
حصص محافظة: إعجابات + تعليقات لكل حساب/يوم — state يمنع التكرار.
"""
import json
import os
import random
import re
import sys
import time
import urllib.parse
import urllib.request

API = "https://zernio.com/api/v1"
KEY = os.environ.get("ZERNIO_KEY", "")
DRY = os.environ.get("DRY_RUN", "0") == "1"
STATE_PATH = "data/engage_state.json"

TARGETS = ["bmw", "bmwm", "bmwusa", "bmwblog", "bmwmotorrad", "bmw_france"]
QUOTA = {"likes": 6, "comments": 3}
ACCOUNTS = [
    {"id": "6b11745b87bfbc9f800c8eb6", "lang": "en", "name": "EN"},
    {"id": "6b002c0ff210ad9fac0f5a4e", "lang": "ar", "name": "AR"},
]
COMMENTS = {
    "en": [
        "That spec is unreal 😮 — stock or tuned?",
        "The E46 era still hits different 🤌",
        "Cleanest build I've seen all week 👏",
        "That colorway though 🔥",
        "Would daily this in a heartbeat 👇",
        "Proper driver's car 🏁",
        "The stance is perfect 👌",
    ],
    "ar": [
        "تفاصيل مجنونة 😮 — أصلي ولا تعديل؟",
        "من أجمل ما رأيت اليوم 👏",
        "التصميم ما زال يتفوق 🔥",
        "سيارة أحلام فعلاً 🏁",
        "لون خرافي 🔥",
        "المقدمة هذه لا تُقاوم 👌",
    ],
}
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}


def log(msg):
    print(msg, flush=True)


def http_get(url, timeout=30, tries=3):
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers=UA)
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.read().decode("utf-8", "ignore")
        except Exception:
            if i == tries - 1:
                return None
            time.sleep(8 * (i + 1))
    return None


def load_state():
    try:
        with open(STATE_PATH, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {"used": [], "day": "", "likes": 0, "comments": 0, "per_acc": {}}


def save_state(st):
    os.makedirs(os.path.dirname(STATE_PATH), exist_ok=True)
    with open(STATE_PATH, "w", encoding="utf-8") as f:
        json.dump(st, f, ensure_ascii=False)


def discover(target):
    """صفحة imginn للحساب → [(code, caption_alt)]، ومعها بحث DuckDuckGo كمصدر ثانٍ."""
    out = []
    html = http_get(f"https://imginn.com/{urllib.parse.quote(target)}/")
    if html:
        alts = re.findall(r'\[!\[([^\]]{20,400})\]\([^)]*\)\]\(https://imginn\.com/p/([A-Za-z0-9_-]+)/', html)
        if alts:
            out = [(c, a) for a, c in alts]
        else:
            out = [(m.group(1), "") for m in re.finditer(r'imginn\.com/p/([A-Za-z0-9_-]+)/', html)]
        seen, uniq = set(), []
        for c, a in out:
            if c not in seen:
                seen.add(c)
                uniq.append((c, a))
        out = uniq
        log(f"[discover] {target}: imginn {len(out)} منشور")
    else:
        log(f"[discover] {target}: imginn محجوب — بحث DDG")
        q = urllib.parse.quote(f"site:instagram.com/p/ {target} BMW")
        ddg = http_get(f"https://html.duckduckgo.com/html/?q={q}", tries=2) or ""
        codes = []
        for m in re.finditer(r"instagram\.com(?:%2F|/)p(?:%2F|/)([A-Za-z0-9_-]{5,})", ddg):
            if m.group(1) not in codes:
                codes.append(m.group(1))
        out = [(c, "") for c in codes[:6]]
        log(f"[discover] {target}: DDG {len(out)} منشور")
    return out


def fetch_ig(code):
    """صفحة إنستغرام المباشر → التاريخ/الإعجابات/المشاهدات."""
    html = http_get(f"https://www.instagram.com/p/{code}/", tries=2)
    if not html:
        return None
    txt = re.sub(r"<[^>]+>", " ", html)
    date = re.search(r"(20\d\d-\d\d-\d\d)", txt)
    likes = re.search(r"([\d,]+)\s+likes?", txt)
    plays = re.search(r"([\d,]+)\s+plays?", txt)
    return {
        "date": date.group(1) if date else "",
        "likes": likes.group(1) if likes else "?",
        "plays": plays.group(1) if plays else "?",
    }


def zapi(method, path, payload=None, idem=None):
    url = API + path
    data = json.dumps(payload).encode() if payload is not None else None
    req = urllib.request.Request(url, data=data, method=method,
                                 headers={"Authorization": f"Bearer {KEY}",
                                          "Content-Type": "application/json",
                                          **({"Idempotency-Key": idem} if idem else {})})
    try:
        with urllib.request.urlopen(req, timeout=45) as r:
            return r.status, r.read().decode()[:200]
    except Exception as e:
        try:
            return e.code, str(e.read().decode()[:200])  # type: ignore[attr-defined]
        except Exception:
            return 0, str(e)


def pick_comment(lang, caption, code):
    low = (caption or "").lower()
    pool = COMMENTS[lang]
    for kw, idx in (("e46", 1), ("m3", 0), ("m5", 0), ("m4", 0), ("color", 3), ("classic", 5)):
        if kw in low:
            return pool[idx]
    try:
        return pool[int(re.sub(r"[^0-9]", "", code[:4]) or "0", 7) % len(pool)]
    except Exception:
        return random.choice(pool)


def main():
    if not KEY and not DRY:
        sys.exit("ZERNIO_KEY missing")
    st = load_state()
    today = time.strftime("%Y-%m-%d")
    if st.get("day") != today:
        st.update({"day": today, "likes": 0, "comments": 0, "per_acc": {}})
    used = set(st.get("used", []))
    per = st.setdefault("per_acc", {})
    st.setdefault("commented", [])

    def room(acc, kind):
        a = per.setdefault(acc, {"likes": 0, "comments": 0})
        return a[kind] < QUOTA[kind]

    off = int(time.strftime("%d")) % len(TARGETS)
    order = TARGETS[off:] + TARGETS[:off]
    candidates = []
    #1) سجل الأهداف المحدَّث من المساعد (الأساسي — يمر من Cloudflare)
    try:
        with open("data/target_feed.json", encoding="utf-8") as f:
            feed = json.load(f)
        for it in feed.get("items", []):
            if it.get("code") and it["code"] not in used:
                candidates.append((it["code"], it.get("caption", ""), it.get("target", "feed")))
        log(f"[feed] سجل الأهداف: {len(candidates)} مرشح (updated {feed.get('updated')})")
    except Exception as e:
        log(f"[feed] سجل الأهداف غير متوفر: {e}")
    #2) اكتشاف مباشر (imginn/DDG) كإضافة إذا السجل ضئيل
    if len(candidates) < 8:
        for t in order[:4]:
            for code, alt in discover(t):
                if code not in used and all(code != c for c, _, _ in candidates):
                    candidates.append((code, alt, t))
            time.sleep(6)
            if len(candidates) >= 10:
                break

    if not candidates:
        log("[engine] لا مرشحين اليوم (اكتشاف محجوب؟) — تخطٍّ سليم")
        save_state(st)
        return

    acted = {"likes": 0, "comments": 0}
    for code, alt, t in candidates[:8]:
        meta = fetch_ig(code) or {}
        min_date = time.strftime("%Y-%m-%d", time.localtime(time.time() - 48 * 3600))
        if meta.get("date") and meta["date"] < min_date:
            log(f"[skip] {code} قديم ({meta.get('date')})")
            continue
        caption = alt or ""
        for acc in ACCOUNTS:
            if not room(acc["id"], "likes") and not room(acc["id"], "comments"):
                continue
            if DRY:
                log(f"[DRY] {acc['name']} → like+comment {code} ({t})")
                acted["likes"] += 1
                continue
            if room(acc["id"], "likes"):
                s, b = zapi("POST", f"/inbox/posts/{code}/like", {"accountId": acc["id"]},
                            idem=f"like-{code}-{acc['id'][:6]}")
                if s < 300:
                    per[acc["id"]]["likes"] += 1
                    acted["likes"] += 1
                log(f"[like] {acc['name']} {code} → {s} {b if s >= 300 else ''}")
                time.sleep(3)
            if room(acc["id"], "comments") and code not in st["commented"]:
                msg = pick_comment(acc["lang"], caption, code)
                s, b = zapi("POST", f"/inbox/comments/{code}",
                            {"accountId": acc["id"], "message": msg},
                            idem=f"cmt-{code}-{acc['id'][:6]}")
                if s < 300:
                    per[acc["id"]]["comments"] += 1
                    acted["comments"] += 1
                    st["commented"].append(code)
                log(f"[comment] {acc['name']} {code} → {s} :: {msg} {b if s >= 300 else ''}")
                time.sleep(4)
            break
        used.add(code)
        st["used"] = list(used)[-300:]

    st["likes"] = st.get("likes", 0) + acted["likes"]
    st["comments"] = st.get("comments", 0) + acted["comments"]
    st["commented"] = st["commented"][-200:]
    save_state(st)
    log(f"[done] إعجابات={acted['likes']} تعليقات={acted['comments']} (تراكمي اليوم: {st['likes']}/{st['comments']})")


if __name__ == "__main__":
    main()
