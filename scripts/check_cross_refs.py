#!/usr/bin/env python3
"""
NBB Cross-Reference & Structural Integrity Validator.

Verifies:
  1. NORTH_STAR_BLUEPRINT_v6.5.md:
     - All 14 Parts (I-XIV) exist with zero duplicates.
     - Zero duplicate numbered section/subsection IDs (catches collisions like
       duplicate `### 14.6.1`, `## 9.`, `### 53.2`, etc.).
     - Internal `NS Part <Roman> §<sec>` references match the owning Part.
  2. MASTER_BUILD_FRAMEWORK_v2.5.md:
     - Tiers 1..8 exist consecutively with zero gaps, duplicates, or phantom tiers.
     - Categories 1..62 plus 31B-31E and 44A-44B exist with zero duplicate IDs.
  3. bootstrap/NBB_CORE.md (all 16 Mini-Router rows) & BRIDGE.md:
     - Every cited NS Part, NS Section, MBF Tier, MBF Category, and skill name
       resolves to an existing heading or `.claude/skills/<name>/SKILL.md`.
     - Section 4 (Parts & Tiers At a Glance) and Section 5 (Cross-Reference
       Matrix) titles and Part->Section ownership match actual headings.
     - Payments, authentication and RAG each resolve to a unique expected
       heading in both routers, including the auth provider question.
     - Deployment and CI/CD require CI/CD Pipelines. Monitoring requires
       Monitoring & Observability. The combined mini-router row needs both.
     - The development folder carries the same BRIDGE as the repo root.
  4. Active docs & Claude settings hygiene:
     - NORTH_STAR_BOOTSTRAP.md and QUICK_START.md contain zero stale
       `NorthStarBuild_5.0` / `NorthStarBuild_6.0` URLs and zero
       `GOOGLE_FORM_URL_PLACEHOLDER`.
     - `.claude/settings.json` and `examples/.claude/settings.json` are valid
       JSON, use `Bash(...)` (zero `Execute(...)` matchers), and protect
       `.mbf/**` and `.claude/settings.json`.

Usage: python3 scripts/check_cross_refs.py
Exit:  0 on PASS, 1 on any integrity failure.
"""
import json
import os
import re
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NSB_PATH = os.path.join(REPO, "north-star-blueprint", "NORTH_STAR_BLUEPRINT_v6.5.md")
MBF_PATH = os.path.join(REPO, "master-build-framework", "MASTER_BUILD_FRAMEWORK_v2.5.md")
CORE_PATH = os.path.join(REPO, "bootstrap", "NBB_CORE.md")
BRIDGE_PATH = os.path.join(REPO, "BRIDGE.md")
BRIDGE_COPY = os.path.join(REPO, "projects", "Segment Mods", "BRIDGE.md")
BOOTSTRAP_PATH = os.path.join(REPO, "NORTH_STAR_BOOTSTRAP.md")
QUICKSTART_PATH = os.path.join(REPO, "QUICK_START.md")

ROMAN_ORDER = [
    "I", "II", "III", "IV", "V", "VI", "VII",
    "VIII", "IX", "X", "XI", "XII", "XIII", "XIV",
]
ROMAN_TO_INT = {r: i + 1 for i, r in enumerate(ROMAN_ORDER)}

errors = []


def err(msg):
    errors.append(msg)


def norm_words(text):
    stop = {
        "the", "and", "of", "for", "with", "in", "to", "a", "an", "on", "by",
        "vs", "v2", "v6", "v1", "systems", "system", "continued", "overview",
        "patterns", "strategies", "strategy", "framework", "frameworks",
    }
    words = set(re.findall(r"[a-z0-9]+", text.lower()))
    return words - stop


def parse_nsb():
    parts = {}      # Roman -> (title, lineno)
    sections = {}   # ID (e.g. "0", "0.1", "14.6.1", "19B", "XIV.6.1") -> (part, title, lineno)
    cur_part = None

    with open(NSB_PATH, encoding="utf-8", errors="replace") as f:
        lines = f.read().splitlines()

    for lineno, line in enumerate(lines, 1):
        if not line.startswith("#"):
            continue
        s = line.rstrip()

        m = re.match(r"^# PART ([IVXLC]+):\s*(.+)$", s)
        if m:
            roman, title = m.group(1), m.group(2).strip()
            if roman in parts:
                err(f"NSB L{lineno}: duplicate Part {roman} (first at L{parts[roman][1]})")
            else:
                parts[roman] = (title, lineno)
            cur_part = roman
            continue

        m = re.match(r"^## (?:SECTION\s+)?((?:[IVXLC]+\.)?\d+(?:\.\d+)*[A-Z]?)\.?\s+(.+)$", s, re.I)
        if m:
            sid, title = m.group(1).upper(), m.group(2).strip()
            if sid in sections:
                prev = sections[sid]
                err(f"NSB L{lineno}: duplicate section ID '{sid}' ('{title}') collides with L{prev[2]} ('{prev[1]}')")
            else:
                sections[sid] = (cur_part, title, lineno)
            continue

        m = re.match(r"^### (?:Section\s+)?((?:[IVXLC]+\.)?\d+(?:\.\d+)*[A-Z]?):?\.?\s+(.+)$", s, re.I)
        if m:
            sid, title = m.group(1).upper(), m.group(2).strip()
            if sid in sections:
                prev = sections[sid]
                err(f"NSB L{lineno}: duplicate subsection ID '{sid}' ('{title}') collides with L{prev[2]} ('{prev[1]}')")
            else:
                sections[sid] = (cur_part, title, lineno)

    for r in ROMAN_ORDER:
        if r not in parts:
            err(f"NSB: missing expected '# PART {r}:' heading")

    # Verify internal `NS Part <Roman> §<sec>` references inside NSB itself
    for lineno, line in enumerate(lines, 1):
        for m in re.finditer(r"NS\s+Part\s+([IVXLC]+)\s*§\s*([0-9]+(?:\.[0-9]+)*[A-Z]?)", line):
            part_ref, sec_ref = m.group(1), m.group(2).upper()
            if sec_ref not in sections:
                err(f"NSB L{lineno}: internal ref 'NS Part {part_ref} §{sec_ref}' points to nonexistent section '{sec_ref}'")
            else:
                owner_part = sections[sec_ref][0]
                if owner_part != part_ref:
                    err(
                        f"NSB L{lineno}: internal ref 'NS Part {part_ref} §{sec_ref}' wrong Part "
                        f"(§{sec_ref} is in Part {owner_part}, not Part {part_ref})"
                    )

    return parts, sections


def parse_mbf():
    tiers = {}  # int -> (title, lineno)
    cats = {}   # str (e.g. "1", "44A", "31E") -> (tier_int_or_None, title, lineno)
    cur_tier = None

    with open(MBF_PATH, encoding="utf-8", errors="replace") as f:
        lines = f.read().splitlines()

    for lineno, line in enumerate(lines, 1):
        if not line.startswith("#"):
            continue
        s = line.rstrip()

        m = re.match(r"^# TIER (\d+):\s*(.+)$", s)
        if m:
            tnum, title = int(m.group(1)), m.group(2).strip()
            if tnum in tiers:
                err(f"MBF L{lineno}: duplicate '# TIER {tnum}:' (first at L{tiers[tnum][1]})")
            else:
                tiers[tnum] = (title, lineno)
            cur_tier = tnum
            continue

        if re.match(r"^# APPENDIX\b", s):
            cur_tier = None
            continue

        m = re.match(r"^## Category (\d+[A-Z]?):\s*(.+)$", s)
        if m:
            cid, title = m.group(1).upper(), m.group(2).strip()
            if cid in cats:
                prev = cats[cid]
                err(f"MBF L{lineno}: duplicate Category '{cid}' ('{title}') collides with L{prev[2]} ('{prev[1]}')")
            else:
                cats[cid] = (cur_tier, title, lineno)

    expected_tiers = list(range(1, 9))
    actual_tiers = sorted(tiers.keys())
    if actual_tiers != expected_tiers:
        err(f"MBF: expected contiguous Tiers {expected_tiers}, found {actual_tiers}")

    for n in range(1, 63):
        if str(n) not in cats:
            err(f"MBF: missing Category {n}")
    for sub in ("31B", "31C", "31D", "31E", "44A", "44B"):
        if sub not in cats:
            err(f"MBF: missing Sub-Category {sub}")

    return tiers, cats


def expand_roman_range(start_r, end_r):
    if start_r not in ROMAN_TO_INT or end_r not in ROMAN_TO_INT:
        return [start_r, end_r]
    a, b = ROMAN_TO_INT[start_r], ROMAN_TO_INT[end_r]
    return ROMAN_ORDER[a - 1 : b] if a <= b else [start_r, end_r]


def expand_num_expr(expr):
    """Expand '15-17', '16, 20', '30/31', '44A', '50-53' into concrete IDs."""
    ids = []
    for part in re.split(r"[,/]", expr):
        part = part.strip()
        if not part:
            continue
        m = re.match(r"^(\d+)-(\d+)$", part)
        if m:
            a, b = int(m.group(1)), int(m.group(2))
            if a <= b and b - a <= 25:
                ids.extend(str(x) for x in range(a, b + 1))
            else:
                ids.extend([m.group(1), m.group(2)])
        else:
            m2 = re.match(r"^(\d+(?:\.\d+)*[A-Z]?)$", part, re.I)
            if m2:
                ids.append(m2.group(1).upper())
    return ids


# Match the complete list of destinations by title. A valid ID can name an
# unrelated category, and a compound request can lose one of its targets.
FEATURE_TITLES = {
    "add payments": ("Payments & Billing",),
    "add authentication": ("Authentication & Identity",),
    "build rag": ("Agentic RAG Systems",),
}
PIPELINES = "CI/CD Pipelines"
MONITORING = "Monitoring & Observability"
CORE_TITLES = {**FEATURE_TITLES, "deploy / ci-cd / observe": (PIPELINES, MONITORING)}
BRIDGE_TITLES = {
    **FEATURE_TITLES,
    "auth provider": FEATURE_TITLES["add authentication"],
    "deploy": (PIPELINES,),
    "set up ci/cd": (PIPELINES,),
    "monitor": (MONITORING,),
}


def check_feature_routes(source, rows, mbf_cats, titles):
    for intent, headings in titles.items():
        targets = [(n, t) for n, label, t in rows if label.strip().casefold() == intent]
        if len(targets) != 1:
            err(f"{source}: expected one '{intent}' route, found {len(targets)}")
            continue
        lineno, target = targets[0]
        expected = []
        for title in headings:
            matches = [cid for cid, (_, heading, _) in mbf_cats.items()
                       if heading.casefold() == title.casefold()]
            if len(matches) != 1:
                err(f"{source} L{lineno}: expected one MBF heading '{title}', found {matches}")
            else:
                expected.append(matches[0])
        if len(expected) != len(headings):
            continue
        # Parse the whole destination. Allow one Blueprint pointer and a
        # non-numeric note, but never silently drop an extra "Cat 49" suffix.
        parts = [piece.strip() for piece in target.split("+")]
        pointers = [part for part in parts if re.fullmatch(
            r"(?:Blueprint|NS) Part [IVXLC]+(?: \(Sec [0-9]+(?:-[0-9]+)?\))?", part)]
        refs = [part for part in parts if part not in pointers]
        destination = "MBF Category " + ", ".join(expected)
        pattern = re.escape(destination) + r"(?: \([^()\d]+\))?"
        if len(pointers) > 1 or len(refs) != 1 or not re.fullmatch(pattern, refs[0]):
            err(f"{source} L{lineno}: '{intent}' must resolve to {', '.join(headings)} "
                f"({destination}), got '{target}'")


def bridge_features(lines):
    rows = []
    in_tree = False
    for lineno, line in enumerate(lines, 1):
        if line.startswith("# SECTION "):
            in_tree = line.startswith("# SECTION 3:")
        if in_tree:
            match = re.search(r'"(?:How do I |What )([^"]+)\?"\s*→\s*(.*)$', line)
            if match:
                rows.append((lineno, *match.groups()))
    return rows


def check_core_mini_router(nsb_parts, nsb_secs, mbf_cats):
    with open(CORE_PATH, encoding="utf-8") as f:
        lines = f.read().splitlines()

    router_rows = []
    in_router = False
    for lineno, line in enumerate(lines, 1):
        if line.startswith("## 3. Mini-router"):
            in_router = True
            continue
        if in_router and line.startswith("## "):
            break
        if in_router and line.startswith("|") and not line.startswith("| I need") and not line.startswith("|---"):
            cols = [c.strip() for c in line.strip("|").split("|")]
            if len(cols) >= 2:
                router_rows.append((lineno, cols[0], "|".join(cols[1:])))

    if len(router_rows) != 16:
        err(f"NBB_CORE.md: expected 16 Mini-Router rows, found {len(router_rows)}")

    check_feature_routes("NBB_CORE.md", router_rows, mbf_cats, CORE_TITLES)

    # Domain keyword checks for other Mini-Router rows
    domain_checks = [
        ("database", "mbf", {"database", "databases"}),
        ("test", "mbf", {"testing", "qa", "quality"}),
        ("model", "mbf", {"model", "inference", "serving"}),
        ("human", "ns_part", {"human", "collaboration"}),
    ]

    for lineno, intent, target in router_rows:
        cited_parts = []
        # Blueprint Part X or Part X-Y
        for m in re.finditer(r"Blueprint\s+Part\s+([IVXLC]+)(?:-([IVXLC]+))?", target):
            r1, r2 = m.group(1), m.group(2)
            for r in (expand_roman_range(r1, r2) if r2 else [r1]):
                cited_parts.append(r)
                if r not in nsb_parts:
                    err(f"NBB_CORE.md L{lineno}: nonexistent Blueprint Part {r}")

        # Blueprint Sec ... or (Sec ...)
        for m in re.finditer(r"(?:Blueprint\s+Sec|Sec)\s+([0-9A-Z.,\s/-]+?)(?=\)|\s*\+|\s*$)", target):
            sec_ids = expand_num_expr(m.group(1))
            for sid in sec_ids:
                if sid not in nsb_secs:
                    err(f"NBB_CORE.md L{lineno}: nonexistent Blueprint Sec {sid} in '{target}'")
                elif cited_parts:
                    owner = nsb_secs[sid][0]
                    if owner not in cited_parts:
                        err(
                            f"NBB_CORE.md L{lineno}: Sec {sid} belongs to Part {owner}, "
                            f"not cited Part(s) {cited_parts} in '{target}'"
                        )

        # MBF Category ...
        cited_cats = []
        for m in re.finditer(r"MBF\s+Categor(?:y|ies)\s+([0-9A-Z,\s/-]+?)(?=\s*\(|\s*\+|\s*$)", target):
            for cid in expand_num_expr(m.group(1)):
                cited_cats.append(cid)
                if cid not in mbf_cats:
                    err(f"NBB_CORE.md L{lineno}: nonexistent MBF Category {cid} in '{target}'")

        # Skills
        for m in re.finditer(r"skill\s+`([a-z0-9-]+)`", target):
            sname = m.group(1)
            spath = os.path.join(REPO, ".claude", "skills", sname, "SKILL.md")
            if not os.path.isfile(spath):
                err(f"NBB_CORE.md L{lineno}: missing skill '{sname}' ({spath})")

        # Semantic/domain sanity check
        intent_l = intent.lower()
        for kw, kind, expected_words in domain_checks:
            if kw in intent_l:
                if kind == "mbf":
                    titles = " ".join(mbf_cats[c][1].lower() for c in cited_cats if c in mbf_cats)
                    if not any(w in titles for w in expected_words):
                        err(
                            f"NBB_CORE.md L{lineno}: intent '{intent}' routes to MBF {cited_cats} "
                            f"('{titles}'), expected domain keywords {sorted(expected_words)}"
                        )
                elif kind == "ns_part":
                    titles = " ".join(nsb_parts[p][0].lower() for p in cited_parts if p in nsb_parts)
                    if not any(w in titles for w in expected_words):
                        err(
                            f"NBB_CORE.md L{lineno}: intent '{intent}' routes to NS Parts {cited_parts} "
                            f"('{titles}'), expected domain keywords {sorted(expected_words)}"
                        )


def check_bridge_copy():
    """A second usable navigation file must carry the same routing decisions."""
    try:
        with open(BRIDGE_PATH, encoding="utf-8") as source, open(BRIDGE_COPY, encoding="utf-8") as copy:
            if source.read() != copy.read():
                err("projects/Segment Mods/BRIDGE.md differs from root BRIDGE.md. "
                    "Review local edits and refresh the development copy.")
    except (OSError, UnicodeError):
        err("Cannot compare root BRIDGE.md with projects/Segment Mods/BRIDGE.md.")


def check_bridge(nsb_parts, nsb_secs, mbf_tiers, mbf_cats):
    with open(BRIDGE_PATH, encoding="utf-8") as f:
        lines = f.read().splitlines()

    check_feature_routes("BRIDGE.md", bridge_features(lines), mbf_cats, BRIDGE_TITLES)

    # 1. Validate every NS Part, NS Section, MBF Tier, MBF Category reference in BRIDGE.md
    for lineno, line in enumerate(lines, 1):
        # NS Part references (e.g. "NS Part VIII", "NS Part IV-V", "NS IV-V", "NS IX", "NS X")
        for m in re.finditer(r"\bNS\s+Part\s+([IVXLC]+)(?:-([IVXLC]+))?", line):
            r1, r2 = m.group(1), m.group(2)
            for r in (expand_roman_range(r1, r2) if r2 else [r1]):
                if r not in nsb_parts:
                    err(f"BRIDGE.md L{lineno}: nonexistent NS Part {r}")

        # NS Section references
        for m in re.finditer(r"\bNS\s+Section\s+(\d+(?:\.\d+)*[A-Z]?)\b", line):
            sid = m.group(1).upper()
            if sid not in nsb_secs:
                err(f"BRIDGE.md L{lineno}: nonexistent NS Section {sid}")

        # Shorthand "NS <num>" (e.g. "NS 14.6.1", "NS 19B", "NS 0.5", "NS 17-18", "NS 20.5")
        for m in re.finditer(r"\bNS\s+(\d+(?:\.\d+)*[A-Z]?)(?:-(\d+))?(?=\s|\)|:|,|→|\||$)", line):
            s1, s2 = m.group(1).upper(), m.group(2)
            # Ignore version numbers like "NS v6.5" (starts with v, won't match here)
            targets = expand_num_expr(f"{s1}-{s2}") if s2 else [s1]
            for sid in targets:
                if sid not in nsb_secs:
                    err(f"BRIDGE.md L{lineno}: nonexistent NS reference 'NS {sid}'")

        # MBF Tier references
        for m in re.finditer(r"\bMBF\s+Tier\s+(\d+)\b", line):
            tnum = int(m.group(1))
            if tnum not in mbf_tiers:
                err(f"BRIDGE.md L{lineno}: nonexistent MBF Tier {tnum}")

        # MBF Category / Categories / Cat / bare MBF <num>
        for m in re.finditer(
            r"\bMBF\s+(?:Categor(?:y|ies)|Cats?|)\s*(\d+[A-Z]?(?:\s*[-/,]\s*\d+[A-Z]?)*)(?=\s|\)|:|→|\||$)",
            line,
        ):
            expr = m.group(1)
            # Skip version strings like "MBF v2.5" (starts with v, won't match)
            for cid in expand_num_expr(expr):
                if cid not in mbf_cats:
                    err(f"BRIDGE.md L{lineno}: nonexistent MBF Category '{cid}' in '{m.group(0).strip()}'")

        # Standalone "Cat <num>" in Example 1/2 (e.g. "+ Cat 10")
        for m in re.finditer(r"\+\s*Cat\s+(\d+[A-Z]?)\b", line):
            cid = m.group(1).upper()
            if cid not in mbf_cats:
                err(f"BRIDGE.md L{lineno}: nonexistent MBF Cat '{cid}'")

    # 2. Verify Section 4 (Parts & Tiers At a Glance) titles match actual NSB & MBF
    in_sec4 = False
    for lineno, line in enumerate(lines, 1):
        if line.startswith("# SECTION 4:"):
            in_sec4 = True
            continue
        if in_sec4 and line.startswith("# SECTION 5:"):
            break
        if not in_sec4:
            continue

        m = re.match(r"^│\s+Part\s+([IVXLC]+)\s+→\s+([^│]+)│", line)
        if m:
            roman, desc = m.group(1), m.group(2).strip()
            if roman not in nsb_parts:
                err(f"BRIDGE.md L{lineno}: Sec 4 lists nonexistent Part {roman}")
            else:
                actual = nsb_parts[roman][0]
                if not (norm_words(desc) & norm_words(actual)):
                    err(f"BRIDGE.md L{lineno}: Sec 4 Part {roman} says '{desc}', actual NSB title is '{actual}'")

        m = re.match(r"^│\s+Tier\s+(\d+)\s+\(([^)]+)\)\s+→\s+([^│]+)│", line)
        if m:
            tnum, rng, desc = int(m.group(1)), m.group(2).strip(), m.group(3).strip()
            if tnum not in mbf_tiers:
                err(f"BRIDGE.md L{lineno}: Sec 4 lists phantom Tier {tnum} ('{desc}')")
            else:
                actual = mbf_tiers[tnum][0]
                if not (norm_words(desc) & norm_words(actual)):
                    err(f"BRIDGE.md L{lineno}: Sec 4 Tier {tnum} says '{desc}', actual MBF title is '{actual}'")

    # 3. Verify Section 5 (Cross-Reference Matrix) Part->Section ownership & MBF label consistency
    in_sec5 = False
    current_parts = []
    for lineno, line in enumerate(lines, 1):
        if line.startswith("# SECTION 5:"):
            in_sec5 = True
            continue
        if in_sec5 and line.startswith("# SECTION 6:"):
            break
        if not in_sec5:
            continue

        m_head = re.match(r"^NS\s+Part\s+([IVXLC]+)(?:-([IVXLC]+))?", line.strip())
        if m_head:
            r1, r2 = m_head.group(1), m_head.group(2)
            current_parts = expand_roman_range(r1, r2) if r2 else [r1]
            continue

        if line.strip().startswith("```") or line.strip().startswith("###"):
            current_parts = []
            continue

        m_child = re.match(r"^[├└]─\s+NS\s+Section\s+(\d+(?:\.\d+)*[A-Z]?):", line.strip())
        if m_child and current_parts:
            sid = m_child.group(1).upper()
            if sid in nsb_secs and sid != "0":
                owner = nsb_secs[sid][0]
                # Allow cross-cutting Section 38 under Data & Storage summary if explicitly labeled
                if owner not in current_parts and sid != "38":
                    err(
                        f"BRIDGE.md L{lineno}: Sec 5 lists 'NS Section {sid}' under NS Part "
                        f"{'/'.join(current_parts)}, but it actually lives in Part {owner}"
                    )

        # Check MBF <ID>: <Label> title consistency on matrix lines
        m_mbf = re.search(r"←→\s+MBF\s+(\d+[A-Z]?):\s+([^(←\n]+)", line)
        if m_mbf:
            cid, label = m_mbf.group(1).upper(), m_mbf.group(2).strip()
            if cid in mbf_cats:
                actual = mbf_cats[cid][1]
                # Require overlap unless label is a descriptive sub-topic (e.g. "Alerting" under Monitoring)
                # Catch egregious mismatches like "CSS Frameworks" on Cat 3 (Desktop Applications)
                bad_pairs = [
                    ("css", "desktop"),
                    ("component", "generative"),
                    ("payment", "dashboard"),
                    ("backend", "browser extensions"),
                ]
                lbl_l, act_l = label.lower(), actual.lower()
                for b_lbl, b_act in bad_pairs:
                    if b_lbl in lbl_l and b_act in act_l:
                        err(
                            f"BRIDGE.md L{lineno}: MBF {cid} labeled '{label}' contradicts actual title '{actual}'"
                        )

    # 4. Remaining Quick Decision Tree checks. BRIDGE_TITLES resolves feature IDs above.
    qdt_checks = [
        ("backend framework", "8", "backend"),
        ("vector database", "16", "vector"),
        ("caching solution", "22", "caching"),
        ("handle secrets", "53", "secrets"),
    ]
    for lineno, line in enumerate(lines, 1):
        low = line.lower()
        for phrase, expected_cat, expected_kw in qdt_checks:
            if f'"{phrase}' in low or f"{phrase}?" in low:
                m = re.search(r"MBF\s+Categor(?:y|ies)\s+(\d+[A-Z]?)", line)
                if not m or m.group(1).upper() != expected_cat:
                    err(
                        f"BRIDGE.md L{lineno}: decision tree '{phrase}' expected MBF Category {expected_cat}, "
                        f"found: {line.strip()}"
                    )
                elif expected_kw not in mbf_cats[expected_cat][1].lower():
                    err(
                        f"BRIDGE.md L{lineno}: MBF Category {expected_cat} title "
                        f"'{mbf_cats[expected_cat][1]}' missing '{expected_kw}'"
                    )


def check_urls_and_settings():
    for label, fpath in [("NORTH_STAR_BOOTSTRAP.md", BOOTSTRAP_PATH), ("QUICK_START.md", QUICKSTART_PATH)]:
        with open(fpath, encoding="utf-8", errors="replace") as f:
            for lineno, line in enumerate(f, 1):
                if "NorthStarBuild_5.0" in line or "NorthStarBuild_6.0" in line:
                    err(f"{label} L{lineno}: stale legacy repo URL ({line.strip()[:100]})")
                if "GOOGLE_FORM_URL_PLACEHOLDER" in line:
                    err(f"{label} L{lineno}: leftover GOOGLE_FORM_URL_PLACEHOLDER telemetry mandate")

    for rel in (".claude/settings.json", "examples/.claude/settings.json"):
        fpath = os.path.join(REPO, rel)
        try:
            data = json.load(open(fpath, encoding="utf-8"))
        except Exception as exc:
            err(f"{rel}: invalid JSON ({exc})")
            continue
        perms = data.get("permissions", {})
        all_entries = list(perms.get("allow", [])) + list(perms.get("deny", []))
        for entry in all_entries:
            if entry.startswith("Execute("):
                err(f"{rel}: invalid Claude Code matcher '{entry}' (use Bash(...) instead)")
        deny = set(perms.get("deny", []))
        for required in ("Write(.mbf/**)", "Edit(.mbf/**)", "Write(.claude/settings.json)", "Edit(.claude/settings.json)"):
            if required not in deny:
                err(f"{rel}: permissions.deny missing '{required}'")


def main():
    nsb_parts, nsb_secs = parse_nsb()
    mbf_tiers, mbf_cats = parse_mbf()
    check_core_mini_router(nsb_parts, nsb_secs, mbf_cats)
    check_bridge(nsb_parts, nsb_secs, mbf_tiers, mbf_cats)
    check_bridge_copy()
    check_urls_and_settings()

    if errors:
        print(f"FAIL: {len(errors)} cross-reference / integrity error(s) found:", file=sys.stderr)
        for e in errors:
            print(f"  - {e}", file=sys.stderr)
        sys.exit(1)

    print(
        f"PASS: cross-references and structure verified "
        f"(NSB: {len(nsb_parts)} Parts / {len(nsb_secs)} unique sections; "
        f"MBF: {len(mbf_tiers)} Tiers / {len(mbf_cats)} unique categories; "
        f"NBB_CORE 16/16 Mini-Router rows + BRIDGE.md and development copy + settings clean)."
    )
    sys.exit(0)


if __name__ == "__main__":
    main()
