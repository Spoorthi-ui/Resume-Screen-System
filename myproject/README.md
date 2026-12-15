# Smart ATS – AI-Powered Resume Screening & HR Recruitment Management

A Django web application that helps HR recruiters screen resumes: upload a PDF/DOCX resume, pick a job role
(or a saved job), paste a job description and instantly get an **ATS compatibility score**, a **job-match score**,
matched/missing skills and improvement suggestions. Candidates, jobs, history and reports are all stored in SQLite.

## Technologies

| Purpose | Tool |
|---|---|
| Backend | Python 3.10+, Django 5 (built-in auth, ORM, forms, templates) |
| Database | SQLite |
| Frontend | HTML, CSS, vanilla JavaScript (own tiny SVG chart code – no chart library, works offline) |
| Resume reading | `pypdf` (PDF), `python-docx` (DOCX) |
| Optional AI | `sentence-transformers` (pre-trained model `all-MiniLM-L6-v2`) |

No Django REST Framework, no microservices, no model training.

## How the "AI" part works (and how it is labelled)

* **ATS compatibility score** – always plain **rule-based** checks (sections, contact info, length, action verbs…). Not AI.
* **Job-match score** (0-100) is a weighted mix of required skills (50), preferred skills (15), overall text similarity (15),
  education (10) and experience (10). Components that the job does not specify are left out and the rest re-weighted.
  * If `sentence-transformers` is installed, the *text similarity* component uses a **pre-trained semantic model** and the
    result is labelled **"AI-assisted"**.
  * Otherwise (default) a **keyword/word-overlap fallback** is used and the result is labelled **"Keyword-based"**.
  * Skill matching itself is always keyword-based (with aliases such as `postgres` → PostgreSQL).
* Classification thresholds are configurable in `config/settings.py` (`MATCH_THRESHOLD = 70`, `PARTIAL_THRESHOLD = 40`).
* The ATS score is an **estimate** and does not guarantee compatibility with any commercial ATS – the app says so on every result.

## Project structure

```
manage.py
requirements.txt
config/                 settings, root urls, wsgi/asgi
accounts/               register / login / logout / profile (Django auth)
screening/
  models.py             Job, Candidate, Screening
  forms.py  views.py  urls.py  admin.py  constants.py
  services/
    extraction.py       file validation, PDF/DOCX text, field parsing
    skills.py           skill vocabulary + role defaults
    ats.py              ATS compatibility checker
    matching.py         job matching (AI + keyword fallback)
    pipeline.py         glue: upload -> analyse -> save
  management/commands/seed_demo.py   optional demo data (labelled "sample")
  tests/                service tests + view tests
templates/              base layout, accounts/, screening/, partials/
static/css/style.css  static/js/app.js
```

## Installation

```bash
python -m venv .venv
source .venv/bin/activate            # Windows: .venv\Scripts\activate
pip install -r requirements.txt

python manage.py migrate             # creates db.sqlite3
python manage.py createsuperuser     # optional, for /admin/
python manage.py runserver
```

Open <http://127.0.0.1:8000/> → **Create an account** → start screening.

### Optional: genuine AI matching

```bash
pip install sentence-transformers    # downloads a ~90 MB model on first use (needs internet once)
```
Set `ENABLE_SEMANTIC_AI=0` in the environment to force the keyword fallback.

### Optional: demo data

```bash
python manage.py seed_demo           # user demo_hr / DemoPass123!  (3 records, all flagged "sample")
```

## Running the tests

```bash
python manage.py test
```
Covers authentication, upload validation, text extraction (PDF & DOCX), ATS scoring, job matching (including the
AI→keyword fallback and configurable thresholds), candidate management, history filters, CSV export, reports and
**privacy between recruiters** (one recruiter can never open another's records or resumes).

## Features ↔ navigation

Dashboard · Screen a Resume · Manage Jobs · Candidates · Screening History · Reports · Profile · Logout

* Dashboard numbers, history and reports are all computed from database records.
* Resumes are stored under `media/resumes/user_<id>/` with random names and are **only** served through an
  ownership-checked download view (`MEDIA_URL` is intentionally not routed).
* CSV export neutralises spreadsheet-formula injection from resume-derived text.

## Known limitations

* Scanned/image-only PDFs have no text layer and are rejected with a clear message (no OCR).
* Name/section detection is heuristic; anything not found is shown as "Not detected" – never guessed.
* The skill vocabulary in `services/skills.py` is a starter list; add your own entries as needed.
* For production set `DJANGO_SECRET_KEY`, `DJANGO_DEBUG=0`, `DJANGO_ALLOWED_HOSTS` and serve static files properly.
