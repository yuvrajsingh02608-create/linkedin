CONNECTED to LinkedIn: NO

## 1. Audit Summary

| Part | Check | Result | Evidence |
| --- | --- | --- | --- |
| Part 1 | Static code search (excluding `.venv`, `node_modules`, `.git`, `screenshots`, `test-results`, `dist`, `__pycache__`, `db.sqlite3`) | PASS | `0` `CONNECTION` hits across `backend/`, `frontend/`, `.env.example`, `README.md`, `requirements.txt`, `package.json`, `scrape_targets.yaml`, and `qa/fixtures/` |
| Part 2 | Configuration & active `CANDIDATE_SOURCE` | PASS | `CANDIDATE_SOURCE='mock'` by default; `ScrapeSource` (`CANDIDATE_SOURCE='scrape'`) enforces explicit domain allowlist (`api.github.com` + enabled `scrape_targets.yaml` hosts) and hard-blocks `linkedin.com`, `licdn.com`, `lnkd.in`. |
| Part 2 | Dependency audit (`requirements.txt`, `package.json`) | PASS | `requirements.txt`: `requests`, `beautifulsoup4`, `pyyaml`, `anthropic`, `responses` (test); `package.json`: `axios`. Zero LinkedIn, stealth, proxy-rotation, or CAPTCHA-bypass packages. |
| Part 3 | Runtime network check (`MockSource`, `CsvSource`, `ScrapeSource` local fixture + Playwright browser) | PASS | `qa/network_audit.txt`: Backend contacted only `127.0.0.1` (local fixture server); Browser contacted only `localhost`. Zero requests to `linkedin.com` or `licdn.com`. |
| Part 4 | Refusal & isolation tests (`qa/test_linkedin_block.py`) | PASS | `8 passed in 0.29s`: refuses `www.linkedin.com`, `linkedin.com`, `in.linkedin.com`, `LINKEDIN.COM`, `www.linkedin.com.evil.com`, and 302 redirects to `linkedin.com` with zero network calls; CSV `linkedin.com` URL stored as plain text only; `api` without key fails clearly without scraping. |

---

## 2. Static Search Hits & Classifications

- `backend/finder/services/sources/scrapers/safety.py`: `BLOCKED_DOMAINS = ("linkedin.com", "licdn.com", "lnkd.in")` — **`BLOCKLIST`**
- `backend/scrape_targets.yaml:4`: `# LinkedIn, licdn.com, and lnkd.in are hard-blocked in code...` — **`DOCUMENTATION`**
- `backend/finder/services/jd_parser.py:23`: `"Selenium"` in `KNOWN_SKILLS` — **`DOCUMENTATION`** (JD keyword literal)
- `frontend/vite.config.js:8`: `proxy: {` — **`DOCUMENTATION`** (Vite local `/api` dev proxy)
- `backend/finder/tests/test_scraper.py` & `qa/test_linkedin_block.py` — **`TEST`**

**`CONNECTION` hits**: **0**

---

## 3. Runtime Hostnames Contacted (`qa/network_audit.txt`)

- **Backend (`MockSource` + `CsvSource` + `ScrapeSource` local fixture)**: `backend:127.0.0.1`
- **Browser (Playwright E2E)**: `browser:localhost`
- **LinkedIn / `licdn.com` / `lnkd.in` requests**: **0**

---

## 4. Re-running This Audit & CI

```bash
./qa/run_linkedin_audit.sh
```

Included in `.github/workflows/qa.yml` (via `./qa/run_all.sh`) and `.git/hooks/pre-commit` (`qa/test_linkedin_block.py`).
