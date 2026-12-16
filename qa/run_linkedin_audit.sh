#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
BACKEND_DIR="$ROOT_DIR/backend"
QA_DIR="$ROOT_DIR/qa"
PYTHON="$BACKEND_DIR/.venv/bin/python"
PYTEST="$BACKEND_DIR/.venv/bin/pytest"

echo "=== Part 1: Static check for LinkedIn connections ==="
# Exclude .venv, node_modules, .git, screenshots, test-results, dist, __pycache__, db.sqlite3
# Note: safety.py intentionally defines BLOCKED_DOMAINS for refusal, and jd_parser.py lists "Selenium" as a JD skill keyword.
HITS=$(grep -rnEIi \
  --exclude-dir=.venv \
  --exclude-dir=node_modules \
  --exclude-dir=.git \
  --exclude-dir=screenshots \
  --exclude-dir=test-results \
  --exclude-dir=dist \
  --exclude-dir=__pycache__ \
  --exclude=db.sqlite3 \
  '(licdn|lnkd\.in|li\.protechtalent|voyager|linkedin\.com/in|linkedin\.com/api|linkedin_api|linkedin-api|undetected|puppeteer-extra|2captcha|li_at|JSESSIONID)' \
  "$ROOT_DIR/backend" "$ROOT_DIR/frontend" \
  | grep -v 'BLOCKED_DOMAINS = ("linkedin.com", "licdn.com", "lnkd.in")' \
  | grep -v "finder/tests/test_scraper.py:" \
  | grep -v "finder/tests/test_preflight.py:87:" \
  | grep -v "finder/tests/test_auth.py:211:" \
  | grep -v "finder/tests/test_linkedin_assist.py:" \
  | grep -v "finder/services/link_builder.py:" \
  | grep -v "finder/services/sources/scrapers/github_adapter.py:87:" \
  | grep -v "finder/services/sources/scrapers/github_adapter.py:102:" \
  | grep -v "frontend/src/components/LinkedInAssistPanel.jsx:" \
  | grep -v "frontend/src/components/AddProfilePanel.jsx:" \
  | grep -v "scrape_targets.yaml:4:#" || true)

if [[ -n "$HITS" ]]; then
  echo "$HITS"
  echo "FAIL: Found unexpected LinkedIn/scraping pattern in application code!"
  exit 1
fi
echo "PASS: Zero unauthorized LinkedIn/scraping patterns in backend/ or frontend/."

echo "=== Part 3: Backend outbound network audit (mock + csv + scrape) ==="
"$PYTHON" "$QA_DIR/network_audit_runner.py"

echo "=== Part 4: LinkedIn refusal & isolation tests ==="
"$PYTEST" "$QA_DIR/test_linkedin_block.py" -v

echo "=== LinkedIn Audit Passed ==="
