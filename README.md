
# Talent Finder

Talent Finder is a full-stack web application built with **React (Vite)** and **Django + Django REST Framework**. A recruiter uploads a job description (`.pdf`, `.docx`, or `.txt`) and selects a target country. The backend extracts the job title and key skills, searches for matching candidates via a pluggable `CandidateSource`, computes a weighted match percentage, and lets the recruiter review, shortlist (mark), and manage searches.

---

## Project Folder Structure

```text
.
├── .env.example
├── README.md
├── backend/
│   ├── requirements.txt
│   ├── manage.py
│   ├── talent_finder/
│   │   ├── __init__.py
│   │   ├── settings.py
│   │   ├── urls.py
│   │   ├── wsgi.py
│   │   ├── asgi.py
│   │   └── celery.py
│   └── finder/
│       ├── __init__.py
│       ├── admin.py
│       ├── apps.py
│       ├── models.py
│       ├── serializers.py
│       ├── views.py
│       ├── urls.py
│       ├── tasks.py
│       ├── migrations/
│       ├── services/
│       │   ├── text_extractor.py
│       │   ├── jd_parser.py
│       │   ├── scoring.py
│       │   └── sources/
│       │       ├── base.py
│       │       ├── mock_source.py
│       │       ├── csv_source.py
│       │       └── api_source.py
│       └── tests/
│           ├── test_scoring.py
│           ├── test_api.py
│           └── test_tasks.py
└── frontend/
    ├── package.json
    ├── index.html
    ├── vite.config.js
    └── src/
        ├── main.jsx
        ├── App.jsx
        ├── index.css
        ├── api.js
        ├── pages/
        │   ├── JobsPage.jsx
        │   ├── NewJobPage.jsx
        │   └── PeoplePage.jsx
        └── components/
            ├── JobsTable.jsx
            ├── CandidatesTable.jsx
            ├── StatusBadge.jsx
            └── ConfirmDialog.jsx
```

---

## Local Setup & Run Instructions

### 1. Environment Variables

Copy `.env.example` to `.env` at the project root:

```bash
cp .env.example .env
```

By default, `CELERY_TASK_ALWAYS_EAGER=True` and `CANDIDATE_SOURCE=mock`, so the app runs end-to-end without Redis or external API keys.

### 2. Backend (Django + DRF)

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python manage.py makemigrations finder
python manage.py migrate
python manage.py runserver 8000
```

### 3. Celery Worker (Optional — when `CELERY_TASK_ALWAYS_EAGER=False`)

Ensure Redis is running (e.g. `redis-server`), set `CELERY_TASK_ALWAYS_EAGER=False` in `.env`, and start the worker from `backend/`:

```bash
cd backend
source .venv/bin/activate
celery -A talent_finder worker --loglevel=info --pool=solo
```

### 4. Frontend (React + Vite)

```bash
cd frontend
npm install
npm run dev
```

Open `http://localhost:5173` in your browser. Vite proxies `/api` requests to `http://127.0.0.1:8000`.

### 5. Running Backend Tests

```bash
cd backend
source .venv/bin/activate
python manage.py test
```

---

## Adding a New `CandidateSource`

1. Create a new file in `backend/finder/services/sources/` (for example, `ats_source.py`).
2. Subclass `CandidateSource` from `finder.services.sources.base` and implement `search(self, title: str, skills: list[str], country: str) -> list[dict]`.
3. Return a list of dicts, each with:
   - `name` (`str`)
   - `profile_url` (`str`)
   - `headline` (`str`)
   - `skills` (`list[str]`)
4. Register your source in `backend/finder/services/sources/__init__.py` inside `get_candidate_source()` and select it via `CANDIDATE_SOURCE` in `.env`.

---

## Data Sourcing & Privacy Compliance

Only **permitted, licensed, or internal data sources** (such as your own candidate CSVs, ATS exports, or official partner APIs) should be connected to Talent Finder. Do **not** use automated scraping or credentialed browser automation against third-party platforms whose Terms of Service prohibit it.

All candidate personal data (names, profile URLs, headlines, skills) must be collected, stored, and processed in compliance with applicable data protection laws—including **India's Digital Personal Data Protection (DPDP) Act** and the **GDPR** where relevant (lawful basis, purpose limitation, data minimization, retention limits, and honoring deletion requests).

---

## Profile Data

To protect candidate privacy, Talent Finder enforces a strict whitelist in [profile_sanitizer.py](backend/finder/services/profile_sanitizer.py) and [CandidateSerializer](backend/finder/serializers.py).

### Allowed Public Professional Fields
- `name`
- `profile_url`
- `headline` (current role or title)
- `company` (current employer, if publicly shown)
- `location` (city or country only; no street address)
- `skills` (list of skills)
- `summary` (short public bio, maximum 300 characters, HTML stripped)
- `source` (provider/source name, e.g. `MockDirectory`, `CSV`, `GitHub`)
- `match_percent`
- `marked`

### Fields Never Collected or Returned
- Email addresses (also stripped from text fields via regex)
- Phone numbers (also stripped from text fields via regex)
- Home / street addresses
- Date of birth
- Photos or avatars
- Gender, family, or marital details
- Salary or compensation data
- Any other private or non-whitelisted attributes

### Lawful Use
Only connect permitted, licensed, or internal candidate sources. Handle all candidate data in accordance with applicable data protection regulations, including **India's Digital Personal Data Protection (DPDP) Act** and the **GDPR** where applicable.

---

## Scraping (Public Sources Only, Never LinkedIn)

When `CANDIDATE_SOURCE=scrape`, Talent Finder uses [ScrapeSource](backend/finder/services/sources/scrape_source.py) with modular adapters in `backend/finder/services/sources/scrapers/`:

1. **GitHubAdapter** (`github_adapter.py`): Queries the official GitHub REST API (`api.github.com`) for public user profiles and top repository languages. Set `GITHUB_TOKEN` in `.env` for higher rate limits.
2. **GenericPageAdapter** (`generic_adapter.py`): Fetches public HTML directories defined in [scrape_targets.yaml](backend/scrape_targets.yaml) using `requests` + `BeautifulSoup`. All example entries are `enabled: false` by default.
3. **PlaywrightAdapter** (`playwright_adapter.py`): Optional headless browser adapter used only when a target has `render_js: true`.

### Adding a New Public Site
1. Add an entry under `targets:` in [scrape_targets.yaml](backend/scrape_targets.yaml) with `enabled: true`, `base_url`, `search_url`, `max_pages`, and CSS `selectors`.
2. Ensure the site's `robots.txt` and Terms of Service permit automated access.

### Safety, `robots.txt`, Rate Limits & LinkedIn Block
Enforced in [safety.py](backend/finder/services/sources/scrapers/safety.py):
- **Domain Allowlist**: Only explicitly allowlisted domains (`api.github.com` and enabled `scrape_targets.yaml` hosts) can be fetched.
- **Hard Blocklist**: `linkedin.com` (and all subdomains), `licdn.com`, and `lnkd.in` are always refused—including mixed-case hosts and after HTTP redirects. Look-alike domains (e.g. `linkedin.com.evil.com`) are refused because they are not in the allowlist.
- **`robots.txt` & Honest Identity**: Checks and caches `robots.txt` per domain, skips disallowed paths, and sends an honest `User-Agent` containing `SCRAPER_CONTACT_EMAIL`.
- **Rate Limits & Caching**: Enforces `SCRAPER_RATE_LIMIT_SECONDS` (default `1.0`s per domain), exponential backoff on `429`/`5xx`, `SCRAPER_MAX_REQUESTS_PER_JOB` cap (default `20`), and 24-hour page caching. No login automation, CAPTCHA solving, proxy rotation, or fingerprint evasion is ever used.

---

## QA and Automation

- **Run full QA suite** (backend tests, frontend build, live API tests, Playwright E2E, and LinkedIn isolation audit):
  ```bash
  make qa
  # or: cd frontend && npm run qa
  ```
- **Watch backend tests**:
  ```bash
  cd frontend && npm run qa:watch
  ```
- **Run LinkedIn isolation audit**:
  ```bash
  ./qa/run_linkedin_audit.sh
  ```
- **Git Pre-Commit Hook**: `.git/hooks/pre-commit` runs backend tests, LinkedIn refusal tests, and the frontend build before every commit.
- **GitHub Actions CI**: [.github/workflows/qa.yml](.github/workflows/qa.yml) runs `./qa/run_all.sh` on every `push` and `pull_request`.
