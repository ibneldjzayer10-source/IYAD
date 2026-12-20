"""اختبارات الإعداد — بلا مكتبات خارجية:
    python3 -m unittest discover -s tests -v
"""
import ast
import re
import sys
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "bmw-empire" / "bmw-empire"))
COMMANDS = ROOT / "bmw-empire" / "bmw-empire" / "commands"


class TopicsSchemaTests(unittest.TestCase):
    """topics.txt العمود الفقري للمحتوى: أي سطر ناقص يكسر التشغيل المجدول."""

    def test_every_pipe_line_has_three_non_empty_parts(self):
        lines = [
            ln
            for ln in (ROOT / "topics.txt").read_text(encoding="utf-8").splitlines()
            if "|" in ln
        ]
        self.assertGreater(len(lines), 0, "topics.txt فارغ أو بلا فواصل |")
        for i, ln in enumerate(lines, 1):
            parts = [p.strip() for p in ln.split("|")]
            self.assertEqual(len(parts), 3, f"سطر {i}: {len(parts)} أقسام بدل 3")
            self.assertTrue(all(parts), f"سطر {i}: يوجد قسم فارغ")


class PublishScriptTests(unittest.TestCase):
    """سكربت النشر: صحيحاً نحوياً ومحفوظاً بضمانات المراجعة."""

    def setUp(self):
        self.src = (ROOT / "scripts" / "publish_reel.py").read_text(encoding="utf-8")

    def test_script_parses(self):
        ast.parse(self.src)

    def test_safety_guards_present(self):
        self.assertIn("retries=3", self.src)        # gdown 6.x حذفت remaining_ok
        self.assertNotIn("remaining_ok=True", self.src)
        self.assertIn("already_published", self.src)  # منع نشر الوصف المكرر
        self.assertIn("status_code >= 300", self.src)  # فحص حقيقي لردود API
        self.assertIn("os.chdir(ROOT)", self.src)
        self.assertIn("RIGHTS_ENFORCE", self.src)  # مفتاح منع المحتوى غير المعتمد
        self.assertIn("MAX_UPLOAD_MB", self.src)  # ترميز متكيّف بالحجم (علاج 413)
        self.assertIn("413", self.src)
        self.assertIn("PEXELS_API_KEY", self.src)  # تجديد اللقطات التلقائي (اختياري)
        self.assertIn("الحلقة", self.src)          # سلسلة ثابتة
        self.assertIn("#أساطيرBMW", self.src)       # هاشتاغ سلسلة + حد 5
        self.assertIn("hook.png", self.src)         # بطاقة الخطّاف الأولى

    def test_topics_unique_captions(self):
        """لا تكرار في عناوين المواضيع — التكرار أضاع يومي 27-28 نوفمبر."""
        caps = []
        text = (ROOT / "topics.txt").read_text(encoding="utf-8")
        for i, ln in enumerate(text.splitlines(), 1):
            if not ln.strip():
                continue
            parts = [x.strip() for x in ln.split("|")]
            self.assertEqual(3, len(parts), f"topics.txt سطر {i}")
            caps.append(parts[1])
        self.assertEqual(len(caps), len(set(caps)), "عناوين مكررة في topics.txt")

    def test_workflow_calls_script(self):
        wf_path = ROOT / ".github" / "workflows" / "main.yml"
        wf = wf_path.read_text(encoding="utf-8")
        self.assertIn("scripts/publish_reel.py", wf)
        self.assertIn("timeout-minutes", wf)
        self.assertIn("concurrency", wf)
        self.assertIn("dry_run", wf)
        src = (ROOT / "scripts" / "publish_reel.py").read_text(encoding="utf-8")
        self.assertIn("inbox/comments", src, "بذرة التعليق التلقائية بعد النشر")
        self.assertIn("'0 12 * * *'", wf, "ريل الظهيرة خارج وادي النوم (بيانات online-followers)")
        try:
            import yaml
        except ImportError:
            self.skipTest("PyYAML غير مثبت — فحص YAML يتخطى محلياً")
        yaml.safe_load(wf)


class EnglishModeTests(unittest.TestCase):
    """الوضع الإنجليزي: الملفات متساوية والسجل موجود والسكربت يعرف LANG_MODE."""

    def test_topics_en_parity(self):
        ar = [ln for ln in (ROOT / "topics.txt").read_text(encoding="utf-8").splitlines() if ln.strip()]
        en = [ln for ln in (ROOT / "topics.en.txt").read_text(encoding="utf-8").splitlines() if ln.strip()]
        self.assertGreaterEqual(len(en), len(ar), "EN يحوي الترجمة + أصول إضافية")
        en_tags, caps = set(), []
        for i, e in enumerate(en, 1):
            pe = [x.strip() for x in e.split("|")]
            self.assertEqual(3, len(pe), f"en سطر {i}: {len(pe)} أقسام")
            en_tags.add(pe[2])
            caps.append(pe[1])
        for i, a in enumerate(ar, 1):
            pa = [x.strip() for x in a.split("|")]
            self.assertEqual(3, len(pa), f"ar سطر {i}: {len(pa)} أقسام")
            self.assertIn(pa[2], en_tags, f"ar سطر {i}: وسوم AR غير موجودة في EN (للمطابقة مع اللقطات)")
        self.assertEqual(len(caps), len(set(caps)), "عناوين مكررة في topics.en.txt")

    def test_en_workflow(self):
        wf = (ROOT / ".github/workflows/main-en.yml").read_text(encoding="utf-8")
        self.assertIn("LANG_MODE: en", wf)
        self.assertIn("TARGET_IG_USER: bmw.legends10", wf)
        self.assertIn("scripts/publish_reel.py", wf)
        self.assertIn("actions/checkout@v5", wf)
        self.assertIn("issues: write", wf)
        self.assertIn("0 21", wf)  # نافذة الموضوع الليلة (الأخبار والكاروسيل في سجلاتهما)
        self.assertIn("0 21", wf)  # ذروة المساء الأمريكية

    def test_script_language_switch(self):
        src = (ROOT / "scripts/publish_reel.py").read_text(encoding="utf-8")
        self.assertIn("LANG_MODE", src)
        self.assertIn("TARGET_IG_USER", src)
        self.assertIn("topics.en.txt", src)
        self.assertIn("en-US-GuyNeural", src)
        self.assertIn("#BMWLegends", src)


class WelcomeVideoTests(unittest.TestCase):
    """فيديو الترحيب: الملف موجود وبثلاثة أقسام والسكربت والسجل يعرفان WELCOME_MODE."""

    def test_welcome_file(self):
        lines = [ln for ln in (ROOT / "welcome.en.txt").read_text(encoding="utf-8").splitlines() if ln.strip()]
        self.assertEqual(1, len(lines))
        parts = [x.strip() for x in lines[0].split("|")]
        self.assertEqual(3, len(parts))
        self.assertIn("Welcome to BMW Legends", parts[1] + parts[0])
        self.assertIn("support", parts[0].lower())

    def test_welcome_mode_wired(self):
        src = (ROOT / "scripts/publish_reel.py").read_text(encoding="utf-8")
        self.assertIn("WELCOME_MODE", src)
        self.assertIn("welcome.en.txt", src)
        wf = (ROOT / ".github/workflows/main-en.yml").read_text(encoding="utf-8")
        self.assertIn("welcome:", wf)
        self.assertIn("WELCOME_MODE", wf)


class TopicOverrideTests(unittest.TestCase):
    """TOPIC_IDX: يسمح باختيار موضوع يدوياً للحلقات الحاسمة."""

    def test_topic_idx_wired(self):
        src = (ROOT / "scripts/publish_reel.py").read_text(encoding="utf-8")
        self.assertIn("TOPIC_IDX", src)
        wf = (ROOT / ".github/workflows/main-en.yml").read_text(encoding="utf-8")
        self.assertIn("topic_idx", wf)


    def test_m5_lineage_script_and_workflow(self):
        """بوستر أجيال M5: سكربت موجود + وركفلو يدوي فقط +7 أجيال بقوة تصاعدية."""
        self.assertTrue((ROOT / "scripts" / "m5_lineage.py").exists())
        wf = (ROOT / ".github" / "workflows" / "lineage-post.yml").read_text(encoding="utf-8")
        self.assertIn("workflow_dispatch", wf)
        self.assertNotIn("cron:", wf)
        src = (ROOT / "scripts" / "m5_lineage.py").read_text(encoding="utf-8")
        for code in ("E28", "E34", "E39", "E60", "F10", "F90", "G90"):
            self.assertIn(f'"{code}"', src)
        self.assertIn("727 hp", src)   # G90 — القوة القصوى

class DailyMixTests(unittest.TestCase):
    """المزيج اليومي للحساب EN: أخبار15 + كاروسيل18 + موضوع21 + محتوى متجدد."""

    def test_news_fetch_cluster(self):
        import sys as _sys
        _sys.path.insert(0, str(ROOT / "scripts"))
        import news_fetch as nf
        a = {"source": "BMW Blog", "title": "BMW M3 Electric Coming In 2027", "desc": "", "link": "x", "date": None}
        b = {"source": "SlashGear", "title": "BMW M3 Electric Coming In 2027", "desc": "", "link": "y", "date": None}
        c = {"source": "Other Site", "title": "Totally Different Story About Golf", "desc": "", "link": "z", "date": None}
        clusters = nf.cluster([a, b, c])
        multi = [cl for cl in clusters if len(cl["sources"]) >= 2]
        self.assertEqual(1, len(multi), "نفس الناشر لا يُعدّ مصدرين + الخبر نفسه يُجمع")
        # bmwblog و BMW Blog مفتاح واحد
        self.assertEqual(nf.pub_key("BMW Blog"), nf.pub_key("bmwblog"))

    def test_news_fetch_sources_10(self):
        import sys as _sys
        _sys.path.insert(0, str(ROOT / "scripts"))
        import news_fetch as nf
        self.assertGreaterEqual(len(nf.SOURCES), 10, "10 مواقع مراقبة على الأقل")

    def test_carousel_data(self):
        data = json.loads((ROOT / "data/carousel_cars.json").read_text(encoding="utf-8"))
        cars = data["cars"]
        self.assertGreaterEqual(len(cars), 4)
        for car in cars:
            self.assertEqual(10, len(car["items"]), f"{car['name']}: يجب 10 عناصر")
            self.assertTrue(all(len(i.strip()) > 15 for i in car["items"]))
            self.assertTrue(car["query"])

    def test_daily_workflows(self):
        news = (ROOT / ".github/workflows/news-daily.yml").read_text(encoding="utf-8")
        car = (ROOT / ".github/workflows/carousel-daily.yml").read_text(encoding="utf-8")
        main_en = (ROOT / ".github/workflows/main-en.yml").read_text(encoding="utf-8")
        self.assertIn("'0 13 * * *'", news)
        self.assertIn("news_fetch.py", news)
        self.assertIn("news_reel.py", news)
        self.assertIn("TARGET_IG_USER: bmw.legends10", news)
        self.assertIn("'0 21 * * *'", main_en)
        self.assertIn("'0 15 * * *'", main_en, "نافذة الموضوع الأصلية مُعادة")
        self.assertNotIn("schedule", car.replace("workflow_dispatch", ""), "الكاروسيل معطّل — خانته صارت ريلز")
        # المزيج =4 ريلز EN (أخبار13 + موضوع15 + موضوع21 + رابع18) + كاروسيل معطّل
        self.assertEqual(4, main_en.count("cron:"))  #15+21+01:30 ذروة أمريكا+18 رابع ريلز

    def test_fresh_visuals_only(self):
        news = (ROOT / "scripts/news_reel.py").read_text(encoding="utf-8")
        car = (ROOT / "scripts/carousel_post.py").read_text(encoding="utf-8")
        self.assertIn("news_img", news)
        self.assertNotIn("gdrive_vids", news, "ريل الأخبار لا يستخدم المكتبة المحفوظة")
        self.assertIn("commons.wikimedia.org", car, "الكاروسيل يبحث في الويب كل مرة")
        self.assertNotIn("gdrive_vids", car)


class PipelineTests(unittest.TestCase):
    """run_pipeline.py وملفات الأوامر الـ20."""

    def test_code_of_reads_every_step(self):
        import run_pipeline  # آمن: لا تأثيرات جانبية عند الاستيراد

        self.assertTrue(run_pipeline.CMD_DIRS, "لا يوجد مجلد commands/ (أو .claude/commands/)")
        for n in run_pipeline.ORDER:
            name, code = run_pipeline.code_of(n)
            ast.parse(code, filename=name)

    def test_missing_step_gives_clear_error(self):
        import run_pipeline

        with self.assertRaises(SystemExit):
            run_pipeline.code_of(99)

    def test_commands_are_twenty_files_with_balanced_fences(self):
        files = sorted(COMMANDS.glob("*.md"))
        self.assertEqual(len(files), 20, f"عدد ملفات الأوامر {len(files)} بدل 20")
        for f in files:
            text = f.read_text(encoding="utf-8")
            self.assertEqual(
                len(re.findall(r"^```", text, re.M)) % 2, 0,
                f"{f.name}: فواصل ``` فردية (سياج ناقص أو زائد)",
            )
            self.assertEqual(
                len(re.findall(r"```python", text)), 1,
                f"{f.name}: يجب أن يحوي كتلة ```python واحدة بالضبط",
            )


if __name__ == "__main__":
    unittest.main()

class GrowthEngineTests(unittest.TestCase):
    """محرك النمو: حصص محافظة + workflow موجود + مصادر اكتشاف بديلة."""

    def test_growth_quotas_conservative(self):
        src = (ROOT / "scripts" / "growth_engage.py").read_text(encoding="utf-8")
        self.assertIn('"likes": 6', src)
        self.assertIn('"comments": 3', src)
        self.assertIn("imginn", src)
        self.assertIn("duckduckgo", src.lower())
        self.assertIn("Idempotency-Key", src)
        self.assertIn("target_feed", src)
        feed = json.loads((ROOT / "data" / "target_feed.json").read_text(encoding="utf-8"))
        self.assertGreaterEqual(len(feed["items"]), 8)
        self.assertTrue(all(it.get("code") for it in feed["items"]))

    def test_growth_workflow(self):
        wf = (ROOT / ".github" / "workflows" / "growth-engage.yml").read_text(encoding="utf-8")
        self.assertIn("growth_engage.py", wf)
        self.assertIn("ZERNIO_KEY", wf)
        self.assertIn("'0 16 * * *'", wf)
        try:
            import yaml
        except ImportError:
            self.skipTest("PyYAML غير مثبت")
        yaml.safe_load(wf)
