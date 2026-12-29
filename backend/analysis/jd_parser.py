"""Finds the skills, degree and years a posting asks for, with Gemini when there is a key and plain rules when not."""

import json
import re

from google import genai
from google.genai import types

from config import settings
from analysis.skill_taxonomy import normalize_skills, SKILL_ALIASES
from database import save_analysis, get_unanalyzed_jobs


# Initialize Gemini client
_client = None


def _get_client():
    """Lazy-initialize the Gemini client."""
    global _client
    if _client is None and settings.gemini_api_key:
        _client = genai.Client(api_key=settings.gemini_api_key)
    return _client


ANALYSIS_PROMPT = """You are a job description analyzer for a CS student job tracker.
Analyze the following job description and extract structured information.

IMPORTANT: Be precise and honest. Only list skills that are explicitly mentioned.
Classify experience level based on what the job actually requires.

Job Title: {title}
Company: {company}
Location: {location}

Job Description:
{description}

Respond ONLY with valid JSON in this exact format (no markdown, no explanation):
{{
    "required_skills": ["skill1", "skill2"],
    "preferred_skills": ["skill1", "skill2"],
    "education_required": "description of education requirement",
    "years_experience": 0,
    "tech_stack": ["tech1", "tech2"],
    "visa_sponsorship": "yes" or "no" or "unknown",
    "red_flags": ["any concerns like 'unpaid' or 'excessive hours expected'"],
    "green_flags": ["positives like 'mentorship program' or 'return offer'"],
    "team_focus": "brief description of what the team works on"
}}
"""


def analyze_job_with_ai(job: dict) -> dict | None:
    """Read a posting with Gemini. None when there is no key, too little text or no usable answer."""
    client = _get_client()
    if not client:
        return None

    description = job.get("description", "")
    if not description or len(description) < 50:
        return None

    # Truncate very long descriptions to save tokens
    if len(description) > 5000:
        description = description[:5000] + "... [truncated]"

    prompt = ANALYSIS_PROMPT.format(
        title=job.get("title", "Unknown"),
        company=job.get("company", "Unknown"),
        location=job.get("location", "Unknown"),
        description=description,
    )

    response = client.models.generate_content(
        model=settings.gemini_model,
        contents=prompt,
        config=types.GenerateContentConfig(temperature=0.1, response_mime_type="application/json"),
    )
    if not response.text:
        return None
    analysis = json.loads(response.text)
    for field in ("required_skills", "preferred_skills", "tech_stack"):
        analysis[field] = normalize_skills(analysis.get(field, []))
    return analysis


# Everyday words and letters. They count only when written as a language in a list or after a joining word.
_LANGUAGE_WORDS = {"go", "c", "r"}
# Everyday words that are a tool only with a capital letter.
_PROPER_NAMES = {"react", "spark", "ray", "swift", "shell", "rust", "ruby", "julia", "triton", "stim", "braket", "flask", "agile"}
_NOT_IN_POSTINGS = {"cv", "spring"}  # a resume and a season far more often than a skill


def _mentions(alias: str, text: str) -> bool:
    if alias in _NOT_IN_POSTINGS:
        return False
    if alias in _PROPER_NAMES:
        return bool(re.search(rf"\b{alias.capitalize()}\b", text))
    if alias in _LANGUAGE_WORDS:
        name = alias.capitalize()
        before = r"(?:[,/(:]\s*|\b(?:in|or|and|with|like|using|know)\s+)"
        after = r"(?=\s*(?:[,/).;]|$)|\s+(?:or|and|programming|code|language|developer|engineer)\b)"
        return bool(re.search(before + name + after, text))
    # Whole words only: "scala" is not in "scalable". Not \b, which fails after "c++".
    return bool(re.search(rf"(?<![\w+#]){re.escape(alias)}(?![\w+#])", text, re.IGNORECASE))


def analyze_job_with_regex(job: dict) -> dict:
    """
    Fallback: Extract basic structured data using regex patterns.
    Less accurate but works without an API key.
    """
    description = job.get("description", "").lower()
    title = job.get("title", "").lower()
    full_text = f"{title} {description}"

    original = f"{job.get('title') or ''}: {job.get('description') or ''}"
    required_skills = []
    for alias, canonical in SKILL_ALIASES.items():
        if canonical not in required_skills and _mentions(alias, original):
            required_skills.append(canonical)

    # Extract years of experience
    years_exp = 0
    exp_match = re.search(r"(\d+)\+?\s*(?:years?|yrs?)\s*(?:of\s+)?(?:experience|exp)", full_text)
    if exp_match:
        years_exp = int(exp_match.group(1))

    # Education
    education = ""
    if any(kw in full_text for kw in ["phd", "ph.d", "doctorate"]):
        education = "PhD preferred"
    elif any(kw in full_text for kw in ["master", "ms ", "m.s."]):
        education = "Master's preferred"
    elif any(kw in full_text for kw in ["bachelor", "bs ", "b.s.", "undergraduate"]):
        education = "Bachelor's required"
    elif any(kw in full_text for kw in ["pursuing", "enrolled", "student"]):
        education = "Currently enrolled student"

    # Red/green flags
    red_flags = []
    green_flags = []

    if "unpaid" in full_text:
        red_flags.append("Unpaid position")
    if years_exp >= 3 and any(kw in title for kw in ["intern", "entry"]):
        red_flags.append(f"Requires {years_exp}+ years for an entry-level role")
    if "no visa" in full_text or "no sponsorship" in full_text:
        red_flags.append("No visa sponsorship")

    if "mentor" in full_text:
        green_flags.append("Mentorship program")
    if "return offer" in full_text:
        green_flags.append("Return offer potential")
    if any(kw in full_text for kw in ["flexible", "hybrid", "remote"]):
        green_flags.append("Flexible work arrangement")
    if "publish" in full_text or "paper" in full_text:
        green_flags.append("Research publication opportunity")

    # Visa
    visa = "unknown"
    if "sponsor" in full_text and "no" not in full_text.split("sponsor")[0][-20:]:
        visa = "yes"
    elif "no sponsor" in full_text or "no visa" in full_text:
        visa = "no"

    return {
        "required_skills": required_skills[:15],  # Cap at 15
        "preferred_skills": [],
        "education_required": education,
        "years_experience": years_exp,
        "tech_stack": required_skills[:10],
        "visa_sponsorship": visa,
        "red_flags": red_flags,
        "green_flags": green_flags,
        "team_focus": "",
    }


def run_analysis_pipeline(limit: int = -1) -> dict:
    """Read every new posting: the first few with Gemini when there is a key, the rest with plain rules."""
    stats = {"total": 0, "ai_analyzed": 0, "regex_analyzed": 0}
    asks_left = settings.gemini_jobs_per_run if settings.gemini_api_key else 0
    for job in get_unanalyzed_jobs(limit=limit):
        analysis = None
        if asks_left > 0:
            asks_left -= 1
            try:
                analysis = analyze_job_with_ai(job)
            except Exception as error:  # a spent quota, a wrong key or no network: plain rules do the rest
                asks_left = 0
                print(f"⚠️ Gemini stopped answering, using plain rules for the rest: {error}")
        stats["ai_analyzed" if analysis else "regex_analyzed"] += 1
        save_analysis(job["id"], analysis or analyze_job_with_regex(job))
        stats["total"] += 1
    print(f"📖 Read {stats['total']} new postings: {stats['ai_analyzed']} with Gemini, {stats['regex_analyzed']} with plain rules")
    return stats


if __name__ == "__main__":
    from database import init_db
    init_db()
    stats = run_analysis_pipeline()
    print(stats)
