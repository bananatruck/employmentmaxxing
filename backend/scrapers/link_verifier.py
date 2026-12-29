"""
Checks that apply links still lead to an open job.

Company boards are not checked here: a job missing from its own board is
closed by the board scan. This covers links found on GitHub lists and Hacker News.
Only a clear answer closes a job. A timeout or a refusal says nothing about it.
"""

from datetime import datetime

import httpx

from database import get_connection
from scrapers.http import client

CLOSED_PHRASES = [
    "page you are looking for doesn't exist",
    "job no longer available",
    "position has been filled",
    "job is closed",
    "this posting has expired",
    "no longer accepting applications",
    "job board you were viewing is no longer active",
]


def is_closed(url: str, http: httpx.Client = client) -> bool | None:
    """True or False when the page says so, None when it could not be read."""
    try:
        page = http.get(url)
    except (httpx.HTTPError, httpx.InvalidURL):
        return None
    if page.status_code in (404, 410):
        return True
    if page.status_code != 200:
        return None
    if "error=true" in str(page.url).lower():  # where Greenhouse sends closed jobs
        return True
    text = page.text.lower()
    return any(phrase in text for phrase in CLOSED_PHRASES)


def verify_database_links(limit: int = 200) -> dict:
    """Checks the links that have waited longest, so that each update moves on to others."""
    conn = get_connection()
    rows = conn.execute(
        "SELECT id, apply_url FROM jobs WHERE is_active = TRUE AND ats_provider IS NULL ORDER BY link_checked_at NULLS FIRST, date_scraped LIMIT ?",
        (limit,),
    ).fetchall()
    answers = {row["id"]: is_closed(row["apply_url"]) for row in rows}
    now = datetime.now().isoformat()
    conn.executemany("UPDATE jobs SET link_checked_at = ? WHERE id = ?", [(now, job_id) for job_id in answers])
    closed = [job_id for job_id, answer in answers.items() if answer]
    conn.executemany("UPDATE jobs SET is_active = FALSE WHERE id = ?", [(job_id,) for job_id in closed])
    conn.commit()
    conn.close()
    stats = {"open": sum(a is False for a in answers.values()), "closed": len(closed), "unknown": sum(a is None for a in answers.values())}
    print(f"🔗 Links checked: {stats}")
    return stats
