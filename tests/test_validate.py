import contextlib
import io
import json
from pathlib import Path
import tempfile
import unittest

from scripts.validate import validate

GOOD = "# Title\n## Category\n### Question?\n- [x] Yes\n- [ ] No\n"

class ValidationTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.manifest = {"schemaVersion": 1, "name": "Test", "packs": []}

    def add(self, name="one", content=GOOD):
        path = f"packs/pl/{name}.md"
        file = self.root / path
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(content, encoding="utf-8")
        self.manifest["packs"].append({"path": path, "language": "pl", "tags": ["general"]})

    def check(self):
        (self.root / "manifest.json").write_text(json.dumps(self.manifest), encoding="utf-8")
        return validate(self.root)

    def test_valid(self):
        self.add()
        errors, warnings = self.check()
        self.assertEqual((errors, warnings), ([], []))

    def test_invalid_structure(self):
        for content in (
            GOOD.replace("## Category\n", ""),
            GOOD + "# Another title\n",
            GOOD + "## Empty\n",
            GOOD + "## category\n### Other?\n- [x] A\n- [ ] B\n",
            GOOD.replace("# Title", "# "),
        ):
            with self.subTest(content=content):
                self.manifest["packs"].clear()
                self.add(content=content)
                errors, _ = self.check()
                self.assertTrue(errors)

    def test_duplicate_answers_and_questions(self):
        self.add(content=GOOD.replace("- [ ] No", "- [ ] YES") +
                 "### question?\n- [x] A\n- [ ] B\n")
        errors, _ = self.check()
        self.assertTrue(any("duplicate answer" in e for e in errors))
        self.assertTrue(any("duplicate question" in e for e in errors))
        self.assertTrue(all("packs/pl/one.md:" in e for e in errors))

    def test_cross_pack_duplicate_is_warning(self):
        self.add()
        self.add("two", GOOD.replace("Question?", "QUESTION?"))
        errors, warnings = self.check()
        self.assertFalse(errors)
        self.assertEqual(len(warnings), 1)

    def test_manifest_type_errors(self):
        self.add()
        self.manifest["schemaVersion"] = True
        self.manifest["packs"][0]["tags"] = [42, {}]
        errors, _ = self.check()
        self.assertGreaterEqual(len(errors), 2)

    def test_missing_and_unindexed(self):
        self.add()
        self.manifest["packs"][0]["path"] = "packs/pl/missing.md"
        errors, _ = self.check()
        self.assertTrue(any("missing.md" in e for e in errors))
        self.assertTrue(any("one.md" in e for e in errors))

    def test_wrong_option_count(self):
        self.add(content=GOOD.replace("- [ ] No\n", ""))
        self.assertTrue(self.check()[0])

    def test_multiple_correct(self):
        self.add(content=GOOD.replace("- [ ] No", "- [x] No"))
        self.assertTrue(self.check()[0])

    def test_invalid_json(self):
        (self.root / "manifest.json").write_text("{", encoding="utf-8")
        self.assertTrue(validate(self.root)[0])

    def test_path_traversal(self):
        self.add()
        self.manifest["packs"][0]["path"] = "packs/pl/../../outside.md"
        self.assertTrue(self.check()[0])

    def test_empty_manifest(self):
        self.assertEqual(self.check(), ([], []))

    def test_fenced_code_is_not_quiz_content(self):
        self.add(content=GOOD + "\n```markdown\n### Fake?\n- [x] fake\n```\n")
        self.assertEqual(self.check(), ([], []))

    def test_only_fenced_question_is_invalid(self):
        self.add(content="# Title\n## Category\n~~~markdown\n### Fake?\n- [x] Yes\n- [ ] No\n~~~\n")
        self.assertTrue(self.check()[0])

    def test_empty_and_plain_list_options(self):
        for extra in ("- [ ]\n", "- ordinary option\n", "1. ordinary option\n"):
            with self.subTest(extra=extra):
                self.manifest["packs"].clear()
                self.add(content=GOOD + extra)
                self.assertTrue(self.check()[0])

    def test_metadata_runtime_limits(self):
        for field, value in (("name", " " * 200 + "A"), ("author", "😀" * 101),
                             ("description", "a" * 2049)):
            with self.subTest(field=field):
                original = self.manifest.copy()
                self.manifest[field] = value
                self.assertTrue(self.check()[0])
                self.manifest = original

    def test_metadata_boundary(self):
        self.manifest.update(name="a" * 200, author="😀" * 100, description="a" * 2048)
        self.assertEqual(self.check(), ([], []))

    def test_duplicate_json_keys(self):
        for raw in ('{"schemaVersion":1,"name":"X","name":"Y","packs":[]}',
                    '{"schemaVersion":1,"name":"X","packs":[{"path":"a","path":"b"}]}'):
            with self.subTest(raw=raw):
                (self.root / "manifest.json").write_text(raw, encoding="utf-8")
                self.assertTrue(any("duplicate JSON key" in e for e in validate(self.root)[0]))

    def test_nonfinite_json(self):
        (self.root / "manifest.json").write_text(
            '{"schemaVersion":1,"name":"X","packs":[],"extra":NaN}', encoding="utf-8")
        self.assertTrue(validate(self.root)[0])

    def test_validation_is_silent(self):
        self.add()
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            self.check()
        self.assertEqual(output.getvalue(), "")


    def test_fenced_code_is_not_a_question(self):
        self.add(content=GOOD + "\n~~~markdown\n### Fake\n- [x] A\n- [ ] B\n~~~\n")
        self.add("two", GOOD.replace("Question?", "Fake"))
        self.assertEqual(self.check(), ([], []))

    def test_fenced_only_pack_is_invalid(self):
        self.add(content="```markdown\n" + GOOD + "```\n")
        self.assertTrue(self.check()[0])

    def test_plain_and_empty_options(self):
        for option in ("- Plain", "- [ ]", "- [ ]   "):
            with self.subTest(option=option):
                self.manifest["packs"].clear()
                self.add(content=GOOD + option + "\n")
                self.assertTrue(self.check()[0])

    def test_metadata_limits(self):
        self.add()
        for field, value in (("name", " " * 200 + "X"), ("author", "😀" * 101),
                             ("description", "x" * 2049)):
            with self.subTest(field=field):
                previous = self.manifest.get(field)
                self.manifest[field] = value
                self.assertTrue(self.check()[0])
                if previous is None:
                    del self.manifest[field]
                else:
                    self.manifest[field] = previous

    def test_duplicate_json_keys(self):
        (self.root / "manifest.json").write_text(
            '{"schemaVersion":1,"name":"A","name":"B","packs":[]}', encoding="utf-8")
        self.assertTrue(validate(self.root)[0])

    def test_validation_is_silent(self):
        self.add()
        with contextlib.redirect_stdout(io.StringIO()) as output:
            self.check()
        self.assertEqual(output.getvalue(), "")

    def test_report_counts(self):
        self.add()
        counts = {}
        (self.root / "manifest.json").write_text(json.dumps(self.manifest), encoding="utf-8")
        self.assertEqual(validate(self.root, counts=counts), ([], []))
        self.assertEqual(counts, {"packs/pl/one.md": 1})

if __name__ == "__main__":
    unittest.main()
