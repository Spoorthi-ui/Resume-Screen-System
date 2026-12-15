"""Shared constants: predefined job roles and statuses."""

JOB_ROLES = [
    "Python Developer",
    "Django Developer",
    "Java Developer",
    "Frontend Developer",
    "Full Stack Developer",
    "Data Analyst",
    "Software Tester",
    "HR Executive",
    "UI/UX Designer",
    "Business Analyst",
]
ROLE_CHOICES = [(r, r) for r in JOB_ROLES]

STATUS_APPLIED = "applied"
STATUS_REVIEW = "under_review"
STATUS_SHORTLISTED = "shortlisted"
STATUS_INTERVIEW = "interview"
STATUS_SELECTED = "selected"
STATUS_REJECTED = "rejected"

STATUS_CHOICES = [
    (STATUS_APPLIED, "Applied"),
    (STATUS_REVIEW, "Under Review"),
    (STATUS_SHORTLISTED, "Shortlisted"),
    (STATUS_INTERVIEW, "Interview Scheduled"),
    (STATUS_SELECTED, "Selected"),
    (STATUS_REJECTED, "Rejected"),
]

MATCHING = "matching"
PARTIAL = "partial"
NOT_MATCHING = "not_matching"
MATCH_CHOICES = [
    (MATCHING, "Matching"),
    (PARTIAL, "Partially Matching"),
    (NOT_MATCHING, "Not Matching"),
]

METHOD_AI = "ai_semantic"
METHOD_KEYWORD = "keyword"
METHOD_CHOICES = [
    (METHOD_AI, "AI semantic matching"),
    (METHOD_KEYWORD, "Keyword-based scoring (no AI)"),
]

ATS_DISCLAIMER = (
    "This ATS compatibility score is an estimate produced by this application's own "
    "rule-based checks. It does not guarantee compatibility with every commercial ATS platform."
)
