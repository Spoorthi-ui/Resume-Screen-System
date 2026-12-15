import io

import docx
from django.core.files.uploadedfile import SimpleUploadedFile

RESUME_TEXT = """Priya Sharma
priya.sharma@example.com | +91 98765 43210

Professional Summary
Backend developer with 3 years of experience building web applications.

Technical Skills
Python, Django, Django REST Framework, SQL, PostgreSQL, Git, Docker, HTML, CSS, JavaScript

Work Experience
Software Developer, Acme Tech  Jan 2021 - Present
- Developed REST APIs serving 10000 users using Django and PostgreSQL
- Improved query performance by 40% through indexing
- Implemented CI/CD pipelines with Docker
- Collaborated with a team of 5 engineers

Education
B.Tech in Computer Science, 2020

Projects
- Resume Parser: built a Django app that extracts skills

Certifications
- Python Certification - Coursera
"""


def make_docx_bytes(text=RESUME_TEXT):
    d = docx.Document()
    for line in text.split("\n"):
        d.add_paragraph(line)
    buf = io.BytesIO()
    d.save(buf)
    return buf.getvalue()


def make_pdf_bytes(text=RESUME_TEXT):
    from reportlab.lib.pagesizes import A4
    from reportlab.pdfgen import canvas
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=A4)
    y = 800
    for line in text.split("\n"):
        c.drawString(50, y, line[:110])
        y -= 14
    c.save()
    return buf.getvalue()


def upload(name, data, content_type="application/octet-stream"):
    return SimpleUploadedFile(name, data, content_type=content_type)
