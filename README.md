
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
1. Add an entry under `targets:` in [scrape_targets.yaml](backend/scrape_targets.yaml) with `enabled: true`, `base_url`, `search_url`, `max_pages`, optional `location_filter` / `keep_unknown_location`, and CSS `selectors`.
2. Ensure the site's `robots.txt` and Terms of Service permit automated access.

### Preflight a Site Before Scraping
Always follow this order before enabling any new site:
1. **Preflight** (checks blocklist, `robots.txt`, login/CAPTCHA walls, Terms/Privacy links, and PII warnings in at most 3 requests):
   ```bash
   python manage.py preflight_scrape https://example.org/search --save-html /tmp/page.html
   ```
2. **Read the site's Terms of Service and Privacy Policy** yourself using the printed links.
3. **Test CSS selectors offline** against the saved HTML (masks emails/phones via `ProfileSanitizer`):
   ```bash
   python manage.py preflight_scrape --html /tmp/page.html --target "Example Public Developer Directory"
   ```
4. **Run the live scrape** only after confirming `robots.txt`, terms, and selectors look clean.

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

---

## LinkedIn Assist (Manual, Link-Only)

Talent Finder **never** connects to, scrapes, or automates logins against LinkedIn. The **LinkedIn assist** workflow is 100% manual and browser-driven:

1. **Search links**: After `process_job` extracts the job title, top 4 skills, and country, [link_builder.py](backend/finder/services/link_builder.py) builds plain-text search URLs (`linkedin_search_url` and `google_search_url`).
2. **Open in your own browser**: On the Results page, the **Find on LinkedIn** panel lets you edit the boolean query and open LinkedIn or Google in your own browser tab (`rel="noopener noreferrer"`), or copy the search text.
3. **Add profiles manually**: Use **Add profile** (single form) or **Paste several** (`name | profile URL | headline | skills` with preview) to save public profile links you found yourself. Tracking parameters are stripped, duplicates are rejected, [ProfileSanitizer](backend/finder/services/profile_sanitizer.py) removes any emails/phones/HTML, and `match_percent` is scored locally with zero outbound network calls.

---

## Authentication

Talent Finder uses **Django session authentication** with **CSRF protection** (`HttpOnly`, `SameSite=Lax` cookies; `Secure` when `DEBUG=False`). Every job and candidate belongs to its `owner`, and users can only view, edit, or delete their own data.

### Creating the First Admin / User
- Run Django's interactive `createsuperuser` command (no default passwords are ever hardcoded):
  ```bash
  cd backend
  source .venv/bin/activate
  python manage.py createsuperuser
  ```
- Self-registration (`/register`) is controlled by `ALLOW_REGISTRATION` in `.env` (default `True`). Set `ALLOW_REGISTRATION=False` to disable public sign-ups.

### Brute-Force Lockout
- Login attempts are rate-limited to **5 failed attempts per 15 minutes** per username and per IP address (returning HTTP `429`). A successful login resets the counter.

### Production Notes
- Set `DEBUG=False` in `.env`.
- Set a strong, random `SECRET_KEY` (never use the dev fallback).
- Serve behind **HTTPS** so `SESSION_COOKIE_SECURE` and `CSRF_COOKIE_SECURE` (`not DEBUG`) protect cookies in transit.
- Configure `ALLOWED_HOSTS`, `CORS_ALLOWED_ORIGINS`, and `CSRF_TRUSTED_ORIGINS` for your production domain.


## UI and design system

The frontend uses a self-contained design system in `frontend/src/styles/tokens.css` with zero external font CDNs, analytics, or icon CDNs:

- **Tokens (`frontend/src/styles/tokens.css`)**: CSS custom properties for light and dark themes (`prefers-color-scheme` + `[data-theme="light" | "dark"]`), a 4 px spacing scale (`--space-1` through `--space-12`), radii, shadows, system font stack (`--font-sans`, `--font-mono`), z-index layers, and reduced-motion support (`prefers-reduced-motion`).
- **Theme & Toasts**: `ThemeContext` remembers the user's light/dark choice in memory with a safe `try/catch` `sessionStorage` fallback; `ToastContext` provides `aria-live="polite"` notifications.
- **Contrast verification**: Run `node frontend/src/styles/contrast-check.mjs` to verify all foreground/background token pairs meet WCAG AA (`>= 4.5:1` for text, `>= 3:1` for UI borders) in both themes.
- **Reusable primitives (`frontend/src/components/ui/`)**: `Button`, `Input`, `Select`, `FileDropzone`, `Card`, `Badge`, `Table`, `Modal`, `SidePanel`, `Tabs`, `Toast`, `Skeleton`, `EmptyState`, `Spinner`, `Tooltip`, `ConfirmDialog`, and inline SVG `Icons`.
