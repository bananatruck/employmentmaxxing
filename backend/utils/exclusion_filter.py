"""
Employmentmaxxing — Exclusion & Eligibility Filter Module
Filters out Defense/Military contractors (including Palantir) and US Citizenship / Security Clearance restricted job postings.
"""

import re

from config import settings

DEFENSE_BLACK_LIST = [
    "palantir", "lockheed martin", "lockheed", "northrop grumman", "northrop", "raytheon", "rtx",
    "general dynamics", "l3harris", "l3 harris", "bae systems", "booz allen hamilton",
    "booz allen", "leidos", "huntington ingalls", "caci", "saic", "aerojet rocketdyne",
    "anduril", "textron", "oshkosh defense", "kratos", "defense intelligence",
]

# Phrases that set a requirement. A plain mention of citizenship is usually the
# equal opportunity paragraph, which says the opposite.
CLEARANCE_PATTERNS = [
    r"u\.?s\.?\s*citizen(?:ship)?\s*(?:is\s*|status\s*is\s*)?(?:required|only)",
    r"(?:must|need to|required to)\s*(?:be|have|hold|possess)\s*(?:an?\s*)?u\.?s\.?\s*(?:citizen|person)",
    r"only\s*u\.?s\.?\s*(?:citizens|persons)",
    r"(?:active|current|obtain|maintain|hold|possess|eligible for|requires?)\s*(?:and maintain\s*)?(?:an?\s*)?(?:active\s*)?(?:u\.?s\.?\s*)?(?:government\s*)?(?:top\s*secret|secret|security|ts/sci|dod)\s*(?:/?\s*sci\s*)?clearance",
    r"(?:security\s*)?clearance\s*(?:is\s*)?required",
]


def is_defense_contractor(company: str = "") -> bool:
    """Check if company is a defense/military contractor on the blacklist."""
    if not company:
        return False
    c_lower = company.lower().strip()
    return any(re.search(rf"\b{re.escape(name)}\b", c_lower) for name in DEFENSE_BLACK_LIST)


def requires_citizenship_or_clearance(description: str = "", title: str = "") -> bool:
    """Scan job title and description text for US Citizenship or Security Clearance requirements."""
    full_text = f"{title} {description}".lower()

    for pattern in CLEARANCE_PATTERNS:
        if re.search(pattern, full_text):
            return True

    return False


def is_job_eligible(job_data: dict) -> tuple[bool, str]:
    """
    Check if a job is eligible.
    Returns (is_eligible, reason_if_excluded).
    """
    company = job_data.get("company", "")
    title = job_data.get("title", "")
    description = job_data.get("description", "")

    if settings.exclude_defense and is_defense_contractor(company):
        return False, f"Defense contractor excluded ({company})"

    if settings.exclude_citizenship_required and requires_citizenship_or_clearance(description, title):
        return False, "US Citizenship / Security Clearance restricted"

    return True, "Eligible"
