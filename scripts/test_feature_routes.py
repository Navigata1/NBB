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
        for source, titles in (("NBB_CORE.md", checks.FEATURE_TITLES), ("BRIDGE.md", checks.BRIDGE_TITLES)):
            for label in titles:
                self.assertRegex(stale, rf"{re.escape(source)} L[0-9]+: '{label}' must resolve")

    def test_provider_alias_must_also_match(self):
        line = next(s for s in self.bridge.splitlines() if '"What auth provider?"' in s)
        broken = self.bridge.replace(line, line.replace("Category 50", "Category 49"))
        self.assertIn("'auth provider' must resolve", self.check(bridge=broken))


if __name__ == "__main__":
    unittest.main()
