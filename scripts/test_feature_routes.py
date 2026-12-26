"""Exercise the production checker against altered rows, without editing source books."""
from pathlib import Path
import re
import tempfile
import unittest
from unittest.mock import patch

import check_cross_refs as checks


class FeatureRoutes(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.parts, cls.sections = checks.parse_nsb()
        cls.book = Path(checks.MBF_PATH).read_text(encoding="utf-8")
        cls.core = Path(checks.CORE_PATH).read_text(encoding="utf-8")
        cls.bridge = Path(checks.BRIDGE_PATH).read_text(encoding="utf-8")

    def check(self, core=None, bridge=None, book=None):
        with tempfile.TemporaryDirectory() as tmp, patch.object(checks, "errors", []):
            cp, bp = Path(tmp, "core.md"), Path(tmp, "bridge.md")
            cp.write_text(core if core is not None else self.core, encoding="utf-8")
            bp.write_text(bridge if bridge is not None else self.bridge, encoding="utf-8")
            fixture = Path(tmp, "catalog.md")
            fixture.write_text(self.book if book is None else book, encoding="utf-8")
            with patch.object(checks, "MBF_PATH", fixture):
                tiers, cats = checks.parse_mbf()
            with patch.object(checks, "CORE_PATH", cp), patch.object(checks, "BRIDGE_PATH", bp):
                checks.check_core_mini_router(self.parts, self.sections, cats)
                checks.check_bridge(self.parts, self.sections, tiers, cats)
            return "\n".join(checks.errors)

    def test_current_pair(self):
        self.assertEqual(self.check(), "")

    def test_development_bridge_matches_and_detects_drift(self):
        with patch.object(checks, "errors", []):
            checks.check_bridge_copy()
            self.assertEqual(checks.errors, [])

        with tempfile.TemporaryDirectory() as tmp:
            mirror = Path(tmp, "bridge.md")
            stale = self.bridge.replace("MBF Category 51", "MBF Category 49", 1)
            self.assertNotEqual(stale, self.bridge)
            for name, data in (("missing", None), ("stale", stale), ("blank", "")):
                with self.subTest(name=name), patch.object(checks, "BRIDGE_COPY", mirror), \
                        patch.object(checks, "errors", []):
                    if data is not None:
                        mirror.write_text(data, encoding="utf-8")
                    checks.check_bridge_copy()
                    self.assertIn("projects/Segment Mods/BRIDGE.md", "\n".join(checks.errors))

    def test_real_but_wrong_id_in_either_source(self):
        for source, text in (("core", self.core), ("bridge", self.bridge)):
            for cid, intent in (("51", "add payments"), ("50", "add authentication"), ("29", "build rag")):
                with self.subTest(source=source, cid=cid):
                    label = f"| {intent} |" if source == "core" else f'"how do i {intent}?"'
                    line, = [row for row in text.splitlines() if label in row.lower()]
                    changed = text.replace(line, line.replace(f"MBF Category {cid}", "MBF Category 49"))
                    self.assertEqual(sum(a != b for a, b in zip(changed.splitlines(), text.splitlines())), 1)
                    self.assertIn(f"'{intent}' must resolve", self.check(**{source: changed}))

    def test_conflicting_or_missing_destination(self):
        for target in ("", "MBF Category 51, 49", "MBF Category 51 + MBF Category 49",
                       "MBF Category 51 + Cat 49", "MBF Category 51 + 49",
                       "MBF Category 51 (also Cat 49)", "MBF Category 51 + Category 49"):
            with self.subTest(target=target):
                bad = self.bridge.replace("MBF Category 51", target)
                self.assertIn("add payments", self.check(bridge=bad))

    def test_ambiguous_heading(self):
        book = self.book + "\n## Category 77: Payments & Billing\n"
        errors = self.check(book=book)
        for source in ("NBB_CORE.md", "BRIDGE.md"):
            self.assertRegex(errors, rf"{re.escape(source)} L[0-9]+: expected one MBF heading 'Payments & Billing'")

    def test_duplicate_or_removed_route(self):
        line = next(s for s in self.bridge.splitlines() if '"How do I add payments?"' in s)
        for new in ("", line + "\n" + line):
            with self.subTest(new=new):
                self.assertIn("expected one 'add payments' route", self.check(bridge=self.bridge.replace(line, new)))

    def test_titles_can_move_through_both_production_checks(self):
        # Permute existing IDs inside their own ranges. Parse the real heading
        # format and remap individual references, including cross-reference rows.
        moved = {"50": "51", "51": "50", "29": "32", "32": "29"}

        def swap(match):
            return match[1] + moved[match[2]]

        book = re.sub(r"^(## Category )(50|51|29|32)(?=:)", swap, self.book, flags=re.M)
        self.assertNotEqual(book, self.book)
        ref = re.compile(r"\b(MBF(?: Category)?\s+)(50|51|29|32)\b(?!\s*-)")
        core, bridge = (ref.sub(swap, text) for text in (self.core, self.bridge))
        ranges = r"MBF (?:Categor(?:y|ies) )?\d+-\d+"
        for before, after in ((self.core, core), (self.bridge, bridge)):
            self.assertEqual(re.findall(ranges, before), re.findall(ranges, after))
        self.assertEqual(self.check(core, bridge, book), "")
        stale = self.check(book=book)
        for source in ("NBB_CORE.md", "BRIDGE.md"):
            labels = ["add payments", "add authentication", "build rag"]
            if source == "BRIDGE.md":
                labels.append("auth provider")
            for label in labels:
                self.assertRegex(stale, rf"{re.escape(source)} L[0-9]+: '{label}' must resolve")

    def test_operation_needs_both_targets(self):
        pair = "MBF Category 43, 55"
        self.assertEqual(self.core.count(pair), 1)
        for wrong in ("43", "55", "43, 43", "43, 49", "43, 55, 49", "43 and 55"):
            with self.subTest(wrong=wrong):
                broken = self.core.replace(pair, "MBF Category " + wrong)
                self.assertIn("'deploy / ci-cd / observe' must resolve", self.check(core=broken))

    def test_each_operation_has_its_own_destination(self):
        for label, destination in (("deploy", "43"), ("set up CI/CD", "43"), ("monitor", "55")):
            line, = (s for s in self.bridge.splitlines() if f'"How do I {label}?"' in s)
            for change in ("", line.replace(f"Category {destination}", "Category 49")):
                with self.subTest(label=label, change=change):
                    self.assertIn(f"'{label.lower()}'", self.check(bridge=self.bridge.replace(line, change)))

    def test_monitoring_tracks_the_heading(self):
        # Swap two catalog headings in the fixture. A stale location must fail
        # in each router even though both category numbers still exist.
        book = re.sub(r"^(## Category )(54|55)(?=:)",
                      lambda m: m[1] + ("55" if m[2] == "54" else "54"), self.book, flags=re.M)
        stale = self.check(book=book)
        self.assertIn("'deploy / ci-cd / observe' must resolve", stale)
        self.assertIn("'monitor' must resolve", stale)
        core = self.core.replace("Category 43, 55", "Category 43, 54")
        bridge = self.bridge.replace("MBF Category 55", "MBF Category 54")
        self.assertEqual(self.check(core, bridge, book), "")

    def test_provider_alias_must_also_match(self):
        line = next(s for s in self.bridge.splitlines() if '"What auth provider?"' in s)
        broken = self.bridge.replace(line, line.replace("Category 50", "Category 49"))
        self.assertIn("'auth provider' must resolve", self.check(bridge=broken))


if __name__ == "__main__":
    unittest.main()
