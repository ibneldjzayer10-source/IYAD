"""اختبارات الإعداد — بلا مكتبات خارجية:
    python3 -m unittest discover -s tests -v
"""
import ast
import re
import sys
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
        self.assertEqual(len(ar), len(en), "عدد المواضيع يجب أن يتطابق بين ar وen")
        caps = []
        for i, (a, e) in enumerate(zip(ar, en), 1):
            pa, pe = [x.strip() for x in a.split("|")], [x.strip() for x in e.split("|")]
            self.assertEqual(3, len(pe), f"en سطر {i}: {len(pe)} أقسام")
            self.assertEqual(pa[2], pe[2], f"en سطر {i}: الوسوم (للمطابقة مع اللقطات) يجب أن تتطابق")
            caps.append(pe[1])
        self.assertEqual(len(caps), len(set(caps)), "عناوين مكررة في topics.en.txt")

    def test_en_workflow(self):
        wf = (ROOT / ".github/workflows/main-en.yml").read_text(encoding="utf-8")
        self.assertIn("LANG_MODE: en", wf)
        self.assertIn("TARGET_IG_USER: bmw.legends10", wf)
        self.assertIn("scripts/publish_reel.py", wf)
        self.assertIn("actions/checkout@v5", wf)
        self.assertIn("issues: write", wf)
        self.assertIn("0 15", wf)  # نافذة أمérica/أوروبا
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
