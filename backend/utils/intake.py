"""What is let into the job list. Every source goes through skip_reason."""

import html
import re

from analysis.classify import classify_job_type, detect_experience_level, says_early_career
from config import settings
from utils.exclusion_filter import is_job_eligible
from utils.us_location import is_us_location

SENIOR = re.compile(
    r"\b(?:senior|sr|lead|principal|director|manager|vp|vice president|head of|staff|architect|executive|chief|distinguished)\b"
    r"|\b(?:engineer|developer|scientist|analyst),? (?:iii|iv|v|[3-9])\b",
    re.IGNORECASE,
)
_YEARS = re.compile(
    r"\b(\d{1,2})\s*(?:\+|plus\b)?\s*(?:(?:-|–|—|to)\s*\d{1,2}\s*\+?\s*)?(?:years?|yrs?)\b[^.;\n]{0,60}?\bexperience",
    re.IGNORECASE,
)


def is_senior_role(title: str) -> bool:
    """Senior, lead or manager, unless the title also says it is an internship or entry level."""
    return bool(SENIOR.search(title or "")) and not says_early_career(title)


def years_asked(text: str) -> int | None:
    """The most years of experience a posting asks for, or None when it does not say."""
    text = re.sub(r"<[^>]+>", " ", html.unescape(text or ""))
    asked = [int(years) for years in _YEARS.findall(re.sub(r"\s+", " ", text))]
    return max(asked, default=None)


def is_early_career(job: dict) -> bool:
    """An internship, co-op or new grad job, or a full-time one that asks for few years."""
    title = job.get("title") or ""
    if is_senior_role(title):
        return False
    if (job.get("experience_level") or detect_experience_level(title)) != "full_time":
        return True
    years = years_asked(job.get("description") or "")
    return years is not None and years <= settings.max_years_experience


def skip_reason(job: dict) -> str | None:
    """Why a job is left out, or None when it is let in."""
    title = job.get("title") or ""
    if not is_us_location(job.get("location") or "", title):
        return "not_us"
    eligible, reason = is_job_eligible(job)
    if not eligible:
        return reason
    if (job.get("job_type") or classify_job_type(title)) == "Other":
        return "not_tech"
    if not is_early_career(job):
        return "not_early_career"
    return None
