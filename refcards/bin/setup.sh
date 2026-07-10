#!/usr/bin/env bash
# One-time setup: create a local Python venv with Playwright + Chromium so the
# refcard renderer can produce PDFs. Safe to re-run (idempotent).
set -euo pipefail

REFCARDS="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"   # .../rails-8.1-cheatsheets/refcards
VENV="$REFCARDS/.venv"

echo "==> Creating venv at $VENV"
python3 -m venv "$VENV"
"$VENV/bin/pip" install --quiet --upgrade pip
"$VENV/bin/pip" install --quiet playwright

echo "==> Downloading Chromium for Playwright (~150 MB, one time)"
"$VENV/bin/python" -m playwright install chromium

"$VENV/bin/python" -c "import playwright; print('==> venv ready:', '$VENV')"
echo "Now run: bin/render-all.sh"
