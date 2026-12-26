"""Exercise the production checker against altered rows, without editing source books."""
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import check_cross_refs as checks


class FeatureRoutes(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.parts, cls.sections = checks.parse_nsb()
        cls.tiers, cls.catalog = checks.parse_mbf()
        cls.core = Path(checks.CORE_PATH).read_text(encoding="utf-8")
        cls.bridge = Path(checks.BRIDGE_PATH).read_text(encoding="utf-8")

    def check(self, core=None, bridge=None, catalog=None):
        with tempfile.TemporaryDirectory() as tmp, patch.object(checks, "errors", []):
            cp, bp = Path(tmp, "core.md"), Path(tmp, "bridge.md")
            cp.write_text(core if core is not None else self.core, encoding="utf-8")
            bp.write_text(bridge if bridge is not None else self.bridge, encoding="utf-8")
            cats = self.catalog if catalog is None else catalog
            with patch.object(checks, "CORE_PATH", cp), patch.object(checks, "BRIDGE_PATH", bp):
                checks.check_core_mini_router(self.parts, self.sections, cats)
                checks.check_bridge(self.parts, self.sections, self.tiers, cats)
            return "\n".join(checks.errors)

    def test_current_pair(self):
        self.assertEqual(self.check(), "")

    def test_real_but_wrong_id_in_either_source(self):
        for source, text in (("core", self.core), ("bridge", self.bridge)):
            for cid, intent in (("51", "add payments"), ("50", "add authentication"), ("29", "build rag")):
                with self.subTest(source=source, cid=cid):
                    changed = text.replace(f"MBF Category {cid}", "MBF Category 49")
                    self.assertIn(f"'{intent}' must resolve", self.check(**{source: changed}))

    def test_conflicting_or_missing_destination(self):
        for target in ("", "MBF Category 51, 49", "MBF Category 51 + MBF Category 49"):
            with self.subTest(target=target):
                bad = self.bridge.replace("MBF Category 51", target)
                self.assertIn("add payments", self.check(bridge=bad))

    def test_ambiguous_heading(self):
        cats = {**self.catalog, "77": self.catalog["51"]}
        self.assertIn("expected one MBF heading 'Payments & Billing'", self.check(catalog=cats))

    def test_duplicate_or_removed_route(self):
        line = next(s for s in self.bridge.splitlines() if '"How do I add payments?"' in s)
        for new in ("", line + "\n" + line):
            with self.subTest(new=new):
                self.assertIn("expected one 'add payments' route", self.check(bridge=self.bridge.replace(line, new)))

    def test_titles_can_move_through_both_production_checks(self):
        # Keep the old slots valid for unrelated references (including ranges).
        # Changing a number in the catalog and in both routers must be enough.
        for old, new in (("51", "77"), ("50", "78"), ("29", "79")):
            with self.subTest(old=old):
                cats = {**self.catalog, new: self.catalog[old], old: self.catalog["49"]}
                before, after = "MBF Category " + old, "MBF Category " + new
                def move_routes(text):
                    return "\n".join(line.replace(before, after) if any(
                        key in line.lower() for key in (*checks.FEATURE_TITLES, "auth provider")
                    ) else line for line in text.splitlines())

                self.assertEqual(self.check(move_routes(self.core), move_routes(self.bridge), cats), "")
                self.assertIn("must resolve", self.check(catalog=cats))

    def test_provider_alias_must_also_match(self):
        line = next(s for s in self.bridge.splitlines() if '"What auth provider?"' in s)
        broken = self.bridge.replace(line, line.replace("Category 50", "Category 49"))
        self.assertIn("'auth provider' must resolve", self.check(bridge=broken))


if __name__ == "__main__":
    unittest.main()
