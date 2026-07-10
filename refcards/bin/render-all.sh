#!/usr/bin/env bash
# Render every content spec in specs/*.json to a PDF (+ HTML sibling) in refcards/.
# Uses the docs-refcard skill's renderer. Requires bin/setup.sh to have been run
# (or set REFCARD_PYTHON to a Python that has playwright+chromium installed).
#
#   bin/render-all.sh                 # render all specs
#   bin/render-all.sh 18-routing      # render one spec by basename
set -euo pipefail

REFCARDS="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"        # <project-root>/refcards
PROJECT_ROOT="$(cd "$REFCARDS/.." && pwd)"                          # project root that holds .claude/ and the *.md
RENDERER="$PROJECT_ROOT/.claude/skills/docs-refcard/scripts/render_refcard.py"

# Pick the interpreter: explicit override > local venv > system python3.
PY="${REFCARD_PYTHON:-$REFCARDS/.venv/bin/python}"
[ -x "$PY" ] || PY="python3"

if [ ! -f "$RENDERER" ]; then
  echo "ERROR: renderer not found at $RENDERER" >&2
  exit 1
fi
if ! "$PY" -c "import playwright" 2>/dev/null; then
  echo "WARN: '$PY' has no playwright — you'll get HTML only, not PDF." >&2
  echo "      Run bin/setup.sh first (or set REFCARD_PYTHON)." >&2
fi

pattern="${1:-*}"
ok=0; fail=0
for f in "$REFCARDS"/specs/${pattern}.json; do
  [ -e "$f" ] || { echo "No specs match: $pattern" >&2; exit 1; }
  bn="$(basename "$f" .json)"
  rm -f "$REFCARDS/$bn.pdf"   # avoid a stale PDF masking a render failure
  if "$PY" "$RENDERER" "$f" "$REFCARDS/$bn.pdf" >/dev/null 2>&1 && [ -s "$REFCARDS/$bn.pdf" ]; then
    ok=$((ok+1)); echo "  ok   $bn.pdf"
  else
    fail=$((fail+1)); echo "  FAIL $bn (see HTML fallback)"
  fi
done
echo "Rendered: $ok PDF(s), $fail failure(s). Output: $REFCARDS/"
