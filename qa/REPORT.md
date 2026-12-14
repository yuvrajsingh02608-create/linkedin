# Talent Finder — Final QA & Compliance Report

## 1. Check Results Summary

| Stage | Check | Result | Evidence |
| --- | --- | --- | --- |
| Stage 1 | Profile whitelist, `ProfileSanitizer`, `Candidate` migration (`0002`), `GET /api/candidates/<id>/`, `MockSource` & `CsvSource` fields | PASS | `manage.py test -v 2` (`test_sanitizer.py`, `test_api.py`, `test_tasks.py`) — all 24 Django tests pass |
| Stage 2 | `ScrapeSource` (`GitHubAdapter`, `GenericPageAdapter`, `PlaywrightAdapter`), `SafeHttpClient` (allowlist, LinkedIn blocklist, `robots.txt`, rate limit, 24h cache, no bypass), `Job.source_log`, `purge_candidates` command | PASS | `test_scraper.py` (6 tests) + `manage.py migrate` (`0003_job_source_log`) |
| Stage 3 | Collapsible `Source details` UI + accessible `View profile` side panel (`Escape`, focus trap, `Open profile`, `375px` & `1280px`) | PASS | `npm run build` (`98 modules`, `482ms`) + `qa/screenshots/04b-profile-panel-desktop.png`, `04c-profile-panel-mobile-375.png`, `10-scrape-source-details.png` |
| Stage 4 | Sanitizer, API, scraper (`responses` + local HTTP fixture server), and LinkedIn refusal tests | PASS | `24` Django tests OK; `8` `qa/test_linkedin_block.py` tests PASSED; `7` `qa/test_live_api.py` tests PASSED |
| Stage 5 | Real-user Playwright browser journey (`.txt`, `.docx`, `.pdf`, bad inputs, `375px`/`1280px`, `View profile`, `Mark`, `Delete`, `ScrapeSource` local fixture) | PASS | `5 passed` (`talent_finder.spec.ts` + `network_audit.spec.ts`) + `1 passed` (`scrape_source.spec.ts`), `0` console/network errors, screenshots in `qa/screenshots/` |
| Stage 6 | LinkedIn isolation audit (`CONNECTED to LinkedIn: NO`) | PASS | `./qa/run_linkedin_audit.sh` PASSED: `0` `CONNECTION` hits, `qa/network_audit.txt` shows only `backend:127.0.0.1` (fixture) and `browser:localhost`, `8/8` refusal tests pass |
| Stage 7 | Automated checks (`qa/run_all.sh`, `make qa`, `npm run qa`, `npm run qa:watch`, `.git/hooks/pre-commit`, `.github/workflows/qa.yml`) | PASS | `make qa` exited `0` cleanly |
| Stage 8 | README sections (`Scraping`, `Profile data`, `QA and automation`) & final report | PASS | `README.md`, `qa/REPORT.md`, `qa/LINKEDIN_AUDIT.md` |

---

## 2. Bugs Found, Root Causes, and Fixes

1. **Parallel Playwright workers colliding on shared SQLite DB**
   - **Cause**: `qa/playwright.config.ts` defaulted to multiple workers sharing `backend/db.sqlite3`.
   - **Fix**: Set `workers: 1` in `qa/playwright.config.ts`.
2. **`scrape_source.spec.ts` timed out on `POST /api/jobs/` when `GitHubAdapter` was enabled by default**
   - **Cause**: `ScrapeSource` invoked `GitHubAdapter` against live `api.github.com` during offline/local-fixture E2E testing.
   - **Fix**: Added `SCRAPER_ENABLE_GITHUB` setting in `backend/talent_finder/settings.py` (default `True`) and `ScrapeSource` (`scrape_source.py`), and set `SCRAPER_ENABLE_GITHUB=False` in `qa/run_all.sh` for the local-fixture E2E stage.
3. **Static audit flagged `scrape_targets.yaml` comment & `db.sqlite3` binary**
   - **Cause**: `grep` matched the documentation comment on line 4 of `backend/scrape_targets.yaml` and binary `db.sqlite3`.
   - **Fix**: Excluded `db.sqlite3` and the `scrape_targets.yaml:4:#` documentation comment in `qa/run_linkedin_audit.sh`.

---

## 3. Fix & Re-test Rounds

- **3 rounds** during Stage 5–6 integration until `make qa` (`./qa/run_all.sh`) passed completely with exit code `0`.

---

## 4. What Could Not Be Verified & Why

- **Live `ApiSource` provider & live `GITHUB_TOKEN` / `ANTHROPIC_API_KEY` calls**: Require external/paid API keys; verified via `responses` mocks and offline stub refusal tests.
- **Live Redis + Celery worker queue (`CELERY_TASK_ALWAYS_EAGER=False`)**: `redis-server` is not installed on this host; async config loading and task registration were verified.
- **`PlaywrightAdapter` (`render_js: true`) against a live JS-rendered external site**: No external JS site is enabled in `scrape_targets.yaml`; `PlaywrightAdapter` enforces the same `SafeHttpClient` allowlist/blocklist/`robots.txt` checks.

---

## 5. Exact Commands to Re-Run Everything

```bash
# Full QA suite (backend tests, frontend build, live API, Playwright E2E, LinkedIn audit)
make qa
# or:
./qa/run_all.sh
# or:
cd frontend && npm run qa

# LinkedIn isolation audit only
./qa/run_linkedin_audit.sh

# Backend test watch mode
cd frontend && npm run qa:watch
```
