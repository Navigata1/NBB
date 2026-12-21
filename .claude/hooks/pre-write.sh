#!/bin/bash
# PreToolUse(Write|Edit) hook for NBB.
# Purpose: BLOCK direct edits to generated Blueprint/MBF monoliths by default
# (exit 2) so authored segments in 'projects/Segment Mods/' remain the sole
# source of truth.
#
# Explicit opt-out: set NBB_ALLOW_MONOLITH_EDIT=1 to bypass the block. Every
# bypass emits an explicit audit warning to stderr.
#
# Reads Claude Code hook JSON from stdin (tool_input.file_path) and degrades
# cleanly on empty/non-monolith payloads.
set -uo pipefail

input="$(cat 2>/dev/null || true)"
file=""
if [ -n "$input" ] && command -v python3 >/dev/null 2>&1; then
  file="$(printf '%s' "$input" | python3 -c 'import sys, json
try:
    d = json.load(sys.stdin)
    ti = d.get("tool_input") if isinstance(d, dict) else {}
    if isinstance(ti, dict):
        print(ti.get("file_path") or ti.get("path") or "")
    elif isinstance(d, dict):
        print(d.get("file_path") or "")
    else:
        print("")
except Exception:
    print("")' 2>/dev/null || true)"
fi
if [ -z "$file" ] && [ -n "$input" ]; then
  file="$(printf '%s' "$input" | sed -nE 's/.*"file_path"[[:space:]]*:[[:space:]]*"([^"]+)".*/\1/p' | head -n 1)"
fi
[ -z "$file" ] && file="${1:-}"
[ -z "$file" ] && exit 0

case "$file" in
  *north-star-blueprint/*|*master-build-framework/*|*NORTH_STAR_BLUEPRINT_v*.md|*MASTER_BUILD_FRAMEWORK_v*.md)
    msg="[NBB] '$file' is a GENERATED monolith. Edit the authored segment under 'projects/Segment Mods/' and run 'bash scripts/merge_nsb_segments.sh' (or 'bash scripts/merge_mbf_segments.sh'). See CLAUDE.md."
    if [ "${NBB_ALLOW_MONOLITH_EDIT:-0}" = "1" ]; then
      ts="$(date -u +"%Y-%m-%dT%H:%M:%SZ" 2>/dev/null || printf 'unknown-time')"
      printf '[NBB AUDIT WARNING] %s bypassing monolith write block for "%s" (NBB_ALLOW_MONOLITH_EDIT=1).\n%s\n' "$ts" "$file" "$msg" >&2
      exit 0
    fi
    printf '%s\nBLOCKED (exit 2). Set NBB_ALLOW_MONOLITH_EDIT=1 only for an explicit, audited override.\n' "$msg" >&2
    exit 2
    ;;
esac
exit 0
