#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
BACKEND_DIR="$ROOT_DIR/backend"
FRONTEND_DIR="$ROOT_DIR/frontend"
QA_DIR="$ROOT_DIR/qa"
PYTHON="$BACKEND_DIR/.venv/bin/python"
PYTEST="$BACKEND_DIR/.venv/bin/pytest"

BACKEND_PID=""
FRONTEND_PID=""
FIXTURE_PID=""
SCRAPE_YAML=""
ENV_BACKUP=""

cleanup() {
  for pid in "$BACKEND_PID" "$FRONTEND_PID" "$FIXTURE_PID"; do
    if [[ -n "$pid" ]] && kill -0 "$pid" 2>/dev/null; then
      kill "$pid" || true
    fi
  done
  if [[ -n "$SCRAPE_YAML" ]] && [[ -f "$SCRAPE_YAML" ]]; then
    rm -f "$SCRAPE_YAML"
  fi
  if [[ -n "$ENV_BACKUP" ]] && [[ -f "$ENV_BACKUP" ]]; then
    mv "$ENV_BACKUP" "$ROOT_DIR/.env"
  fi
}
trap cleanup EXIT

if [[ -f "$ROOT_DIR/.env" ]]; then
  ENV_BACKUP="$ROOT_DIR/.env.qa_bak"
  mv "$ROOT_DIR/.env" "$ENV_BACKUP"
fi

echo "=== Stage 1: Backend static & unit checks ==="
cd "$BACKEND_DIR"
"$PYTHON" manage.py check
"$PYTHON" manage.py makemigrations --check --dry-run
"$PYTHON" manage.py test -v 2

echo "=== Stage 1: Frontend build ==="
cd "$FRONTEND_DIR"
npm run build

echo "=== Stage 2: Generate QA fixtures ==="
"$PYTHON" "$QA_DIR/generate_fixtures.py"

echo "=== Stage 3 & 5: Start servers & run Live API + Playwright E2E (MockSource) ==="
cd "$BACKEND_DIR"
rm -f db.sqlite3
rm -rf media/jds
"$PYTHON" manage.py migrate --noinput
DEBUG=True CANDIDATE_SOURCE=mock "$PYTHON" manage.py runserver 8000 --noreload > "$QA_DIR/backend_qa.log" 2>&1 &
BACKEND_PID=$!

cd "$FRONTEND_DIR"
npm run dev -- --port 5173 > "$QA_DIR/frontend_qa.log" 2>&1 &
FRONTEND_PID=$!

for i in $(seq 1 30); do
  if curl -sf http://127.0.0.1:8000/api/jobs/ >/dev/null 2>&1 && curl -sf http://localhost:5173/ >/dev/null 2>&1; then
    break
  fi
  sleep 0.5
done

cd "$ROOT_DIR"
"$PYTEST" "$QA_DIR/test_live_api.py" -v

cd "$QA_DIR"
npx playwright test e2e/auth_flow.spec.ts e2e/talent_finder.spec.ts e2e/network_audit.spec.ts e2e/linkedin_assist.spec.ts e2e/ui_visual_a1y.spec.ts

echo "=== Stage 5: Playwright E2E (ScrapeSource with local fixture HTTP server) ==="
kill "$BACKEND_PID" || true
wait "$BACKEND_PID" 2>/dev/null || true
BACKEND_PID=""

"$PYTHON" -c '
import http.server
class H(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def do_GET(self):
        if self.path == "/robots.txt":
            self.send_response(200); self.end_headers(); self.wfile.write(b"User-agent: *\nAllow: /\n"); return
        if self.path.startswith("/search"):
            self.send_response(200); self.send_header("Content-Type", "text/html"); self.end_headers()
            self.wfile.write(b"<html><body><div class=\"card\"><span class=\"name\">Ananya Verma</span><a class=\"link\" href=\"/profiles/ananya\">Profile</a><span class=\"headline\">Senior Python Developer</span><span class=\"company\">CloudScale</span><span class=\"location\">Bengaluru, India</span><span class=\"skill\">Python</span><span class=\"skill\">Django</span><p class=\"summary\">Public developer profile.</p></div></body></html>")
            return
        self.send_response(404); self.end_headers()
http.server.HTTPServer(("127.0.0.1", 18081), H).serve_forever()
' &
FIXTURE_PID=$!

SCRAPE_YAML="$(mktemp /tmp/tf_scrape_targets.XXXXXX.yaml)"
cat > "$SCRAPE_YAML" <<'EOF'
targets:
  - name: "LocalFixtureDir"
    enabled: true
    render_js: false
    base_url: "http://127.0.0.1:18081"
    search_url: "http://127.0.0.1:18081/search?q={query}&page={page}"
    max_pages: 1
    selectors:
      item: ".card"
      name: ".name"
      profile_link: "a.link"
      headline: ".headline"
      company: ".company"
      location: ".location"
      skills: ".skill"
      summary: ".summary"
EOF

cd "$BACKEND_DIR"
DEBUG=True CANDIDATE_SOURCE=scrape SCRAPE_TARGETS_PATH="$SCRAPE_YAML" SCRAPER_RATE_LIMIT_SECONDS=0 SCRAPER_ENABLE_GITHUB=False \
  "$PYTHON" manage.py runserver 8000 --noreload >> "$QA_DIR/backend_qa.log" 2>&1 &
BACKEND_PID=$!

for i in $(seq 1 30); do
  if curl -sf http://127.0.0.1:8000/api/jobs/ >/dev/null 2>&1; then
    break
  fi
  sleep 0.5
done

cd "$QA_DIR"
RUN_SCRAPE_E2E=1 npx playwright test e2e/scrape_source.spec.ts

echo "=== Stage 6: LinkedIn isolation audit ==="
"$QA_DIR/run_linkedin_audit.sh"

echo "=== All QA checks passed ==="
