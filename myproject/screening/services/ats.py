"""Rule-based ATS compatibility checker (pure Python, no Django imports).

This is ordinary rule-based scoring - NOT AI. The score is an estimate and
does not guarantee compatibility with any commercial ATS.
"""
import re

ACTION_VERBS = {
    "developed", "built", "designed", "implemented", "led", "managed", "created", "improved",
    "optimized", "optimised", "delivered", "analyzed", "analysed", "automated", "tested",
    "deployed", "maintained", "launched", "coordinated", "reduced", "increased", "collaborated",
    "integrated", "migrated", "mentored", "organized", "organised", "recruited", "conducted",
    "established", "streamlined", "engineered", "architected", "resolved", "supported",
}

DISCLAIMER = (
    "This ATS compatibility score is an estimate produced by this application's own "
    "rule-based checks. It does not guarantee compatibility with every commercial ATS platform."
)


def check_ats(text, parsed):
    """Return score (0-100) plus breakdown, issues, suggestions and strengths."""
    breakdown, issues, suggestions, strengths, missing = [], [], [], [], []
    sections = set(parsed.get("sections_found", []))

    def add(label, points, maximum, note=""):
        breakdown.append({"label": label, "points": round(points, 1), "max": maximum, "note": note})
        return points

    # ---- contact information (15)
    pts = 0
    if parsed.get("name"):
        pts += 5
    else:
        issues.append("Candidate name could not be detected at the top of the resume.")
        suggestions.append("Put the full name as the first line of the resume.")
    if parsed.get("email"):
        pts += 5
    else:
        issues.append("No email address found.")
        suggestions.append("Add a professional email address in the header.")
    if parsed.get("phone"):
        pts += 5
    else:
        issues.append("No phone number found.")
        suggestions.append("Add a reachable phone number in the header.")
    if pts == 15:
        strengths.append("Complete contact information (name, email, phone).")
    add("Contact information", pts, 15)

    # ---- sections
    def section_points(key, label, maximum, advice):
        present = key in sections
        if present:
            strengths.append(f"{label} section is present.")
        else:
            missing.append(label)
            suggestions.append(advice)
        return add(f"{label} section", maximum if present else 0, maximum)

    section_points("summary", "Professional Summary", 8,
                   "Add a 2-3 line professional summary or career objective near the top.")
    section_points("education", "Education", 10,
                   "Add an Education section listing degree, institution and year.")
    section_points("experience", "Work Experience", 14,
                   "Add a Work Experience (or Internship) section with roles, companies and dates.")
    section_points("projects", "Projects", 6,
                   "Add a Projects section describing relevant work and technologies used.")
    section_points("certifications", "Certifications", 4,
                   "List relevant certifications or courses, if any.")

    # ---- skills section (14): presence 7 + variety 7
    skills = parsed.get("skills", [])
    pts = 0
    if "skills" in sections:
        pts += 7
        strengths.append("Dedicated Skills section is present.")
    else:
        missing.append("Skills")
        suggestions.append("Add a clearly labelled Skills section listing tools and technologies.")
    pts += min(len(skills), 8) / 8 * 7
    add("Skills section & variety", pts, 14, f"{len(skills)} recognised skills")

    # ---- readability / length (12)
    words = parsed.get("word_count", 0)
    pts = 0
    if 250 <= words <= 1000:
        pts += 6
        strengths.append(f"Good resume length ({words} words).")
    elif words < 250:
        issues.append(f"Resume is very short ({words} words); ATS tools and recruiters have little to assess.")
        suggestions.append("Expand roles, projects and skills with concrete detail (aim for 300-800 words).")
        pts += 2
    else:
        issues.append(f"Resume is very long ({words} words).")
        suggestions.append("Trim to the most relevant content; one to two pages is typical.")
        pts += 3
    lines = [ln for ln in text.split("\n") if ln.strip()]
    long_lines = [ln for ln in lines if len(ln) > 220]
    bullets = [ln for ln in lines if re.match(r"\s*[-•*▪●◦·]\s+", ln)]
    if len(long_lines) > 3:
        issues.append("Several very long lines/paragraphs found; dense text is hard for ATS parsers and readers.")
        suggestions.append("Break long paragraphs into short bullet points.")
    else:
        pts += 3
    if len(bullets) >= 4:
        pts += 3
        strengths.append("Uses bullet points for easy scanning.")
    else:
        suggestions.append("Use bullet points to describe responsibilities and achievements.")
    add("Readability & structure", pts, 12)

    # ---- content quality / keywords (17)
    pts = 0
    lowered = text.lower()
    verbs_used = {v for v in ACTION_VERBS if re.search(rf"\b{v}\b", lowered)}
    verb_pts = min(len(verbs_used), 5)
    pts += verb_pts
    if len(verbs_used) < 3:
        issues.append("Few action verbs (e.g. developed, led, implemented) were found.")
        suggestions.append("Start bullet points with strong action verbs such as 'Developed' or 'Implemented'.")
    else:
        strengths.append("Uses action verbs to describe work.")
    numbers = re.findall(r"\d+\s?%|\$\s?\d+|\b\d{2,}\+?\s+(?:users|clients|customers|projects|candidates|members|requests)", lowered)
    if numbers:
        pts += 5
        strengths.append("Includes quantified achievements.")
    else:
        issues.append("No measurable achievements (numbers, percentages) were found.")
        suggestions.append("Quantify results, e.g. 'reduced load time by 30%'.")
    pts += min(len(skills), 7)
    add("Content quality & keywords", pts, 17)

    # ---- formatting red flags (no points; informational)
    if "�" in text:
        issues.append("Unreadable/garbled characters were found; the file may use unusual fonts or encoding.")
    if re.search(r"\|.*\|.*\|", text) and len(re.findall(r"\|", text)) > 20:
        issues.append("Table-style layout detected; some ATS platforms read tables poorly.")
        suggestions.append("Prefer a simple single-column layout without tables or text boxes.")
    letters = [ch for ch in text if ch.isalpha()]
    if letters and sum(ch.isupper() for ch in letters) / len(letters) > 0.5:
        issues.append("Most of the text is in capital letters, which hurts readability.")

    score = int(round(min(100, sum(b["points"] for b in breakdown))))
    return {
        "score": score,
        "breakdown": breakdown,
        "missing_sections": missing,
        "issues": issues,
        "suggestions": suggestions,
        "strengths": strengths,
        "disclaimer": DISCLAIMER,
        "method": "Rule-based checks (not AI)",
    }
