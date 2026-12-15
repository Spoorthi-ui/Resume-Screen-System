"""Skill vocabulary and helpers (pure Python, no Django imports).

SKILLS maps a canonical skill name to extra spellings. ROLE_DEFAULTS gives
sensible required/preferred skills for each predefined role so that a role can
be screened even when the recruiter pastes only a short description.
"""
import re

SKILLS = {
    # languages
    "Python": ["python3"],
    "Java": [],
    "JavaScript": ["js", "ecmascript", "es6"],
    "TypeScript": ["ts"],
    "C++": ["cpp"],
    "C#": ["csharp", "c sharp"],
    "PHP": [],
    "Go": ["golang"],
    "Kotlin": [],
    "R": ["r programming"],
    "SQL": ["t-sql", "pl/sql"],
    "HTML": ["html5"],
    "CSS": ["css3"],
    # web / frameworks
    "Django": [],
    "Django REST Framework": ["drf", "django rest"],
    "Flask": [],
    "FastAPI": [],
    "Spring Boot": ["springboot"],
    "Spring": ["spring framework"],
    "Hibernate": [],
    "React": ["react.js", "reactjs"],
    "Angular": ["angularjs"],
    "Vue": ["vue.js", "vuejs"],
    "Node.js": ["nodejs", "node js"],
    "Express": ["express.js"],
    "Bootstrap": [],
    "Tailwind CSS": ["tailwind"],
    "jQuery": [],
    "REST API": ["rest apis", "restful", "restful api"],
    "GraphQL": [],
    "Microservices": ["microservice"],
    # data
    "MySQL": [],
    "PostgreSQL": ["postgres"],
    "SQLite": [],
    "MongoDB": ["mongo"],
    "Redis": [],
    "Pandas": [],
    "NumPy": [],
    "Matplotlib": [],
    "Scikit-learn": ["sklearn", "scikit learn"],
    "Machine Learning": ["ml"],
    "Data Analysis": ["data analytics", "data analyst"],
    "Data Visualization": ["data visualisation"],
    "Power BI": ["powerbi"],
    "Tableau": [],
    "Excel": ["ms excel", "microsoft excel", "advanced excel"],
    "Statistics": ["statistical analysis"],
    "ETL": [],
    # tools / devops
    "Git": [],
    "GitHub": [],
    "Docker": [],
    "Kubernetes": ["k8s"],
    "AWS": ["amazon web services"],
    "Azure": [],
    "Linux": [],
    "CI/CD": ["ci cd", "continuous integration", "jenkins"],
    "Maven": [],
    "Jira": [],
    # testing
    "Manual Testing": [],
    "Automation Testing": ["test automation", "automated testing"],
    "Selenium": [],
    "Test Cases": ["test case", "test planning"],
    "Bug Tracking": ["defect tracking", "bug reporting"],
    "JUnit": [],
    "TestNG": [],
    "Postman": [],
    "API Testing": [],
    "Pytest": [],
    "Cypress": [],
    "Regression Testing": [],
    # design
    "Figma": [],
    "Adobe XD": ["xd"],
    "Wireframing": ["wireframes", "wireframe"],
    "Prototyping": ["prototype", "prototypes"],
    "User Research": [],
    "UI Design": ["ui design"],
    "UX Design": ["ux design"],
    "Adobe Photoshop": ["photoshop"],
    "Adobe Illustrator": ["illustrator"],
    "Usability Testing": [],
    # business / HR
    "Requirements Gathering": ["requirement gathering", "requirements analysis"],
    "Business Analysis": [],
    "Stakeholder Management": ["stakeholder communication"],
    "User Stories": ["user story"],
    "Process Modeling": ["process modelling", "bpmn"],
    "Agile": [],
    "Scrum": [],
    "Recruitment": ["talent acquisition", "recruiting"],
    "Onboarding": [],
    "Employee Engagement": [],
    "Payroll": [],
    "Performance Management": [],
    "HR Policies": ["hr policy"],
    "Interviewing": ["interview scheduling"],
    "Communication": ["communication skills"],
    "Problem Solving": ["problem-solving"],
    "Leadership": [],
    "Teamwork": ["team player"],
    "OOP": ["object oriented", "object-oriented", "oops"],
    "Data Structures": ["dsa", "algorithms"],
}

ROLE_DEFAULTS = {
    "Python Developer": (["Python", "SQL", "Git", "REST API"], ["Django", "Flask", "Docker", "Pandas"]),
    "Django Developer": (["Python", "Django", "SQL", "REST API", "Git"], ["Django REST Framework", "PostgreSQL", "Docker", "HTML", "CSS"]),
    "Java Developer": (["Java", "Spring Boot", "SQL", "OOP", "Git"], ["Hibernate", "Microservices", "Maven", "Docker"]),
    "Frontend Developer": (["HTML", "CSS", "JavaScript", "React", "Git"], ["TypeScript", "Bootstrap", "Figma", "REST API"]),
    "Full Stack Developer": (["HTML", "CSS", "JavaScript", "Python", "SQL", "Git"], ["React", "Django", "Node.js", "Docker", "REST API"]),
    "Data Analyst": (["SQL", "Excel", "Python", "Data Analysis", "Data Visualization"], ["Power BI", "Tableau", "Pandas", "Statistics"]),
    "Software Tester": (["Manual Testing", "Test Cases", "Bug Tracking", "Selenium"], ["Automation Testing", "API Testing", "Postman", "Jira"]),
    "HR Executive": (["Recruitment", "Onboarding", "Communication", "HR Policies"], ["Payroll", "Employee Engagement", "Performance Management", "Interviewing"]),
    "UI/UX Designer": (["Figma", "Wireframing", "Prototyping", "User Research"], ["Adobe XD", "Usability Testing", "HTML", "CSS"]),
    "Business Analyst": (["Requirements Gathering", "Business Analysis", "SQL", "Stakeholder Management"], ["Excel", "Agile", "User Stories", "Power BI"]),
}


def _build_lookup():
    lookup = {}
    for canon, aliases in SKILLS.items():
        lookup[canon.lower()] = canon
        for a in aliases:
            lookup.setdefault(a.lower(), canon)
    return lookup


_LOOKUP = _build_lookup()
# Canonical names that are also ordinary English words / single letters. They only count
# when written exactly as capitalised below (e.g. "Go", "R"), never as lowercase prose.
_CASE_SENSITIVE = {"R", "Go", "Spring", "Express"}


def _pattern(term, flags=re.IGNORECASE):
    return re.compile(r"(?<![A-Za-z0-9+#.])" + re.escape(term) + r"(?![A-Za-z0-9+#])", flags)


_PATTERNS = {term: _pattern(term) for term in _LOOKUP}


def normalize_skill(name):
    """Map a recruiter-typed skill to its canonical spelling when we know it."""
    name = (name or "").strip()
    return _LOOKUP.get(name.lower(), name)


def contains_term(text, term):
    term = term.strip()
    if not term:
        return False
    pat = _PATTERNS.get(term.lower()) or _pattern(term.lower())
    return bool(pat.search(text))


def has_skill(text, skill):
    """True if `text` mentions `skill` or any known alias of it."""
    canon = normalize_skill(skill)
    if canon in _CASE_SENSITIVE:
        return bool(_pattern(canon, 0).search(text))
    terms = {canon.lower(), skill.strip().lower()}
    terms.update(a.lower() for a in SKILLS.get(canon, []))
    return any(contains_term(text, t) for t in terms)


def find_skills(text):
    """Return canonical skills found anywhere in `text` (sorted, no duplicates)."""
    found = []
    for canon in SKILLS:
        if has_skill(text, canon):
            found.append(canon)
    return sorted(found, key=str.lower)


def role_defaults(role):
    req, pref = ROLE_DEFAULTS.get(role, ([], []))
    return list(req), list(pref)
