"""Direct course lookup for the per-turn knowledge reference.

Call 332 (9 Oct 2026): "I would want to know the topics for data science"
retrieved a student testimonial instead of the Data Science syllabus, and
"what courses are available" retrieved the demo-booking text -- keyword
search ranks any chunk mentioning "data science"/"courses". When the caller
names a course (or asks which courses exist), that course's own syllabus
documents (doc_id "syllabus__<key>__*", see the knowledge base) are loaded
directly and put first. Tenants without such documents get nothing extra.
"""

from __future__ import annotations

import re
from typing import Any, List, Optional

# Checked in order; the first matching courses win (at most two per turn).
COURSES = (
    ("prompt_engineering", ("prompt", "ப்ராம்ட்", "பிராம்ட்", "ப்ராம்ப்ட்", "பிராம்ப்ட்")),
    ("generative_agentic_ai", ("generative", "agentic", "genai", "gen ai", "ஜெனரேட்டிவ்", "ஏஜென்டிக்", "ஏஜன்டிக்")),
    ("ai_agent_development", ("agent development", "ai agent", "ஏஜென்ட் டெவலப்")),
    ("ai_machine_learning", ("machine learning", " ml ", "ai & ml", "ai ml", "மெஷின்", "மிஷின்", "மஷின்", "லெர்னிங்", "லேர்னிங்")),
    ("data_science_analytics", ("data science", "data analytic", "data analysis", "analytics", "டேட்டா", "டாட்டா")),
    ("python_full_stack", ("full stack", "fullstack", "ஃபுல் ஸ்டாக்", "புல் ஸ்டாக்", "ஃபுல்ஸ்டாக்", "web development")),
    ("digital_marketing", ("marketing", "மார்க்கெட்டிங்", "மார்கெட்டிங்", "seo")),
    ("business_leaders", ("business leader", "msme", "for managers", "executive program")),
    ("ai_leadership_mastery", ("leadership",)),
    ("linkedin_workshop", ("linkedin", "லிங்க்டின்", "லிங்க்ட்இன்")),
    ("python_programming", ("python", "பைத்தான்", "பைதான்", "பய்தான்")),
    ("internships", ("internship", "இன்டர்ன்ஷிப்", "இன்டென்சிப்", "இண்டர்ன்ஷிப்")),
)
_CATALOG_PATTERNS = (
    "what courses", "which courses", "available courses", "courses available", "course list",
    "list of courses", "all courses", "courses do you", "courses you offer", "what are the courses",
    "என்ன course", "எந்த course", "என்ன கோர்ஸ்", "எந்த கோர்ஸ்", "courses இருக்கு", "கோர்ஸ் இருக்கு",
    "என்னென்ன course", "என்னென்ன கோர்ஸ்",
)
MAX_COURSES = 2


_NON_WORD = re.compile("[^0-9a-z&஀-௿ ]+")


def _normalise(text: str) -> str:
    return " " + re.sub(r"\s+", " ", _NON_WORD.sub(" ", (text or "").lower())).strip() + " "


def course_keys(text: str) -> List[str]:
    value = _normalise(text)
    keys = [key for key, words in COURSES if any(w in value for w in words)]
    if "python_full_stack" in keys and "python_programming" in keys:
        keys.remove("python_programming")
    if "ai_agent_development" in keys and "generative_agentic_ai" in keys and "agent development" not in value:
        keys.remove("ai_agent_development")
    return keys[:MAX_COURSES]


def is_catalog_question(text: str) -> bool:
    value = _normalise(text)
    return value.strip() in {"course", "courses", "கோர்ஸ்", "கோர்ஸ்கள்"} or any(p in value for p in _CATALOG_PATTERNS)


def course_facts(
    db: Any, tenant_id: Optional[int], transcript: str, recent_assistant_text: str = "",
) -> str:
    """The named course's syllabus documents (or the course list), as reference lines."""
    if db is None or tenant_id is None:
        return ""
    keys = course_keys(transcript)
    if not keys:
        # A follow-up ("what are its modules?") about the course just discussed.
        from_context = course_keys(recent_assistant_text[-200:])
        keys = from_context if len(from_context) == 1 else []
    patterns = [f"syllabus\\_\\_{key}\\_\\_%" for key in keys]
    if is_catalog_question(transcript):
        patterns.insert(0, "syllabus\\_\\_catalog\\_\\_%")
    if not patterns:
        return ""
    lines: List[str] = []
    cursor = db.cursor()
    for pattern in patterns:
        cursor.execute(
            """SELECT chunk_text FROM knowledge_chunks
               WHERE tenant_id=%s AND doc_id LIKE %s ORDER BY doc_id, chunk_index""",
            (tenant_id, pattern),
        )
        for row in cursor.fetchall() or []:
            text = row["chunk_text"] if isinstance(row, dict) else row[0]
            if text:
                lines.append(f"- {text}")
    return "\n".join(lines)
