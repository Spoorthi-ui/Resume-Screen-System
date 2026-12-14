# AI-Powered ATS Resume Checker & HR Recruitment Management System

A complete, professional Django application that combines:

1. **Module A — ATS Resume Checker**  
   Upload PDF/DOCX resumes and receive transparent ATS compatibility scores (structure, formatting, sections, contact info, keywords).

2. **Module B — HR Recruitment Management**  
   Create jobs, upload candidate resumes, run AI semantic matching against job descriptions, rank candidates, manage pipeline statuses, schedule interviews, and view analytics.

Built for portfolio demonstration and HR recruiter interviews.

---

## Tech Stack

| Layer        | Technology                                      |
|--------------|-------------------------------------------------|
| Backend      | Python 3, Django 5/6                            |
| API          | Django REST Framework (ready for extension)     |
| Database     | SQLite                                          |
| Frontend     | Django Templates, HTML5, CSS3                   |
| Resume parse | PyMuPDF (PDF), python-docx (DOCX)               |
| AI / NLP     | sentence-transformers (`all-MiniLM-L6-v2`)       |
| Similarity   | Cosine similarity via scikit-learn              |

**No paid APIs required.** Core AI runs locally after the model is downloaded once.

---

## Quick Start

```bash
# 1. Create virtual environment (recommended)
python -m venv venv
source venv/bin/activate   # Windows: venv\Scripts\activate

# 2. Install dependencies
pip install -r requirements.txt

# 3. Apply migrations
python manage.py migrate

# 4. Create a superuser (optional, for admin)
python manage.py createsuperuser

# 5. Run the development server
python manage.py runserver
```

Open http://127.0.0.1:8000/

Register a recruiter account, then explore Dashboard → ATS Checker → Create Job → Upload Resumes.

---

## AI Explained (Beginner-Friendly)

### ATS Compatibility Score (rule-based, not a neural net)

The system inspects the extracted text for:

- Contact fields (name, email, phone) via regex  
- Standard section headings (Summary, Skills, Experience, Education, …)  
- Formatting risks (tables, very low text yield → possible scanned PDF)  
- Presence of identifiable technical/soft skills from a curated dictionary  

Each category produces a sub-score. A weighted sum (configurable in `settings.py` → `ATS_SCORE_WEIGHTS`) becomes the overall **ATS Score (0–100)**.

> This is an *estimated* compatibility score. Real ATS products differ; treat the number as guidance.

### Job Match Score (semantic AI + rules)

1. **Required / preferred skill overlap** — dictionary matching against the job’s skill lists.  
2. **Semantic similarity** — the pre-trained model `sentence-transformers/all-MiniLM-L6-v2` converts resume text and job description into vectors; cosine similarity measures how close the *meanings* are.  
3. **Experience range** and **education keyword** checks.

Weights live in `settings.JOB_MATCH_WEIGHTS`.

**ATS Score and Job Match Score are always independent.** A resume can be highly ATS-friendly yet a weak match for a specific role.

The first time semantic matching runs, the model (~80 MB) is downloaded automatically from Hugging Face.

---

## Project Structure

```
resume_screening/          (project root)
├── manage.py
├── requirements.txt
├── README.md
├── config/
│   ├── settings.py
│   ├── urls.py
│   └── wsgi.py
├── recruitment/
│   ├── models.py
│   ├── views.py
│   ├── forms.py
│   ├── urls.py
│   ├── admin.py
│   ├── services/
│   │   ├── resume_parser.py
│   │   ├── ats_checker.py
│   │   ├── text_preprocessor.py
│   │   ├── skill_extractor.py
│   │   ├── semantic_matcher.py
│   │   └── candidate_ranker.py
│   └── templates/
│       ├── base.html, landing.html, dashboard.html
│       ├── accounts/, ats/, jobs/, candidates/, interviews/, reports/
├── static/css/style.css
└── media/                 (uploaded resumes)
```

---

## Main Features

- Recruiter registration / login / profile / password change  
- Professional dashboard with live statistics  
- ATS Resume Checker (standalone + with optional job description)  
- Job CRUD (create, edit, activate/deactivate, delete)  
- Multi-resume upload with automatic parsing & scoring  
- AI candidate ranking & screening results page  
- Candidate list with search, filters, sort, pagination  
- Detailed candidate profile, status pipeline, notes, history  
- Interview scheduling and feedback  
- Analytics page + CSV export  
- Fairness: no use of gender, age, religion, ethnicity, photos, etc. for ranking  

---

## Configuration

In `config/settings.py`:

```python
ATS_SCORE_WEIGHTS = {
    'structure_formatting': 25,
    'sections': 25,
    'readability': 20,
    'contact': 10,
    'keyword_content': 20,
}

JOB_MATCH_WEIGHTS = {
    'required_skills': 40,
    'semantic_similarity': 30,
    'experience': 20,
    'education': 10,
}

SENTENCE_TRANSFORMER_MODEL = 'sentence-transformers/all-MiniLM-L6-v2'
```

---

## License

Portfolio / educational use. Extend freely for your own demos and interviews.
