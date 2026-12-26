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

    def remap(self, *pairs):
        """Move individual catalog entries and references in memory. Preserve ranges."""
        moved = {k: v for a, b in pairs for k, v in ((a, b), (b, a))}
        ref = re.compile(r"\bMBF (?:Cat(?:egory)? )?(\d+[A-Z]?(?:[,/] *\d+[A-Z]?)*)\b(?!-)")
        ranges = re.compile(r"\bMBF (?:Cat(?:s|egory|egories)? )?\d+-\d+")

        def replace_id(match):
            return moved.get(match[0], match[0])

        def replace_ref(match):
            ids = re.sub(r"\d+[A-Z]?", replace_id, match[1])
            return match[0][:-len(match[1])] + ids

        book = re.sub(r"^(## Category )(\d+[A-Z]?)(?=:)",
                      lambda m: m[1] + moved.get(m[2], m[2]), self.book, flags=re.M)
        self.assertNotEqual(book, self.book)
        core, bridge = (ref.sub(replace_ref, text) for text in (self.core, self.bridge))
        for before, after in ((self.core, core), (self.bridge, bridge)):
            self.assertEqual(ranges.findall(before), ranges.findall(after))
            self.assertEqual(ref.sub(replace_ref, after), before)
        return core, bridge, book

    def test_titles_can_move_through_both_production_checks(self):
        core, bridge, book = self.remap(("50", "51"), ("29", "32"))
        self.assertIn("MBF 16/32", bridge)
        self.assertIn("MBF Cat 51 (Clerk)", bridge)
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
        for wrong in ("43", "55", "43, 43", "43, 49", "55, 43", "43, 55, 49", "43 and 55"):
            with self.subTest(wrong=wrong):
                broken = self.core.replace(pair, "MBF Category " + wrong)
                self.assertIn("'deploy / ci-cd / observe' must resolve", self.check(core=broken))

    def test_each_operation_has_its_own_destination(self):
        for label, destination in (("deploy", "43"), ("set up CI/CD", "43"), ("monitor", "55")):
            line, = (s for s in self.bridge.splitlines() if f'"How do I {label}?"' in s)
            opposite = "55" if destination == "43" else "43"
            for wrong in ("", "49", opposite, "43, 55", "55, 43"):
                change = line.replace(f"Category {destination}", f"Category {wrong}") if wrong else ""
                with self.subTest(label=label, change=change):
                    self.assertIn(f"'{label.lower()}'", self.check(bridge=self.bridge.replace(line, change)))

    def test_operation_titles_move_independently_and_together(self):
        pipelines, monitoring = ("43", "45"), ("55", "54")
        for pairs in ((pipelines,), (monitoring,), (pipelines, monitoring)):
            with self.subTest(pairs=pairs):
                core, bridge, book = self.remap(*pairs)
                ci = "45" if pipelines in pairs else "43"
                obs = "54" if monitoring in pairs else "55"
                self.assertIn(f"MBF Category {ci}, {obs} |", core)
                for part in (f"MBF {ci}: CI/CD Pipelines", f"MBF {obs}: Monitoring & Observability",
                             f"MBF {ci}, {obs}: Deployment & Alerting", f"MBF 28/{obs}",
                             f"MBF Cat {ci} (GitHub Actions)", f"MBF Cat {obs} (Sentry",
                             f"MBF {ci} | Who promotes", f"W17 | MBF {obs} |"):
                    self.assertIn(part, bridge)
                self.assertEqual(self.check(core, bridge, book), "")
                old_core = self.check(self.core, bridge, book)
                self.assertIn("'deploy / ci-cd / observe' must resolve", old_core)
                old_bridge = self.check(core, self.bridge, book)
                for intent, pair in (("deploy", pipelines), ("set up ci/cd", pipelines),
                                     ("monitor", monitoring)):
                    self.assertEqual(f"'{intent}' must resolve" in old_bridge, pair in pairs)

    def test_extra_category_fails_in_every_selected_row(self):
        for source, rows, labels, text in (
            ("core", [(n, s.split("|")[1], "") for n, s in enumerate(self.core.splitlines(), 1)
                      if s.startswith("|")], checks.CORE_TITLES, self.core),
            ("bridge", checks.bridge_features(self.bridge.splitlines()), checks.BRIDGE_TITLES, self.bridge),
        ):
            for label in labels:
                with self.subTest(source=source, label=label):
                    n, = (n for n, name, _ in rows if name.strip().casefold() == label)
                    lines = text.splitlines()
                    lines[n-1] = lines[n-1].rstrip(" |") + " + Cat 49" + (" |" if source == "core" else "")
                    errors = self.check(**{source: "\n".join(lines)})
                    self.assertIn(f"'{label}' must resolve", errors)

    def test_provider_alias_must_also_match(self):
        line = next(s for s in self.bridge.splitlines() if '"What auth provider?"' in s)
        broken = self.bridge.replace(line, line.replace("Category 50", "Category 49"))
        self.assertIn("'auth provider' must resolve", self.check(bridge=broken))


if __name__ == "__main__":
    unittest.main()
