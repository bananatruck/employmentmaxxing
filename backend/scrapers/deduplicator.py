"""Merges rows that are the same job: one link, or one company and title found in two sources."""

import json
import re

from rapidfuzz import fuzz

from database import get_connection

TITLE_THRESHOLD = 85  # percent alike
COMPANY_THRESHOLD = 90


def _level_marks(title: str) -> set[str]:
    """ "Engineer I" and "Engineer II" read almost the same and are not."""
    return set(re.findall(r"\b(?:\d+|i{1,3}|iv|v)\b", title.lower()))


def _same_job(a: dict, b: dict) -> bool:
    if a["apply_url"] and a["apply_url"] == b["apply_url"]:
        return True
    return (
        a["source"] != b["source"]
        and fuzz.ratio(a["company"].lower().strip(), b["company"].lower().strip()) >= COMPANY_THRESHOLD
        and fuzz.ratio(a["title"].lower().strip(), b["title"].lower().strip()) >= TITLE_THRESHOLD
        and _level_marks(a["title"]) == _level_marks(b["title"])
    )


def deduplicate_jobs() -> dict:
    """Keep one row of each job, a company's own board before a list, and note every source it was found in."""
    conn = get_connection()
    jobs = [dict(row) for row in conn.execute(
        """SELECT id, title, company, source, all_sources, apply_url FROM jobs WHERE is_active = TRUE
           ORDER BY ats_provider IS NULL, date_scraped"""
    )]
    kept: list[dict] = []
    merged = 0
    for job in jobs:
        first = next((other for other in kept if _same_job(other, job)), None)
        if first is None:
            kept.append(job)
            continue
        sources = set(json.loads(first["all_sources"] or "[]")) | set(json.loads(job["all_sources"] or "[]"))
        first["all_sources"] = json.dumps(sorted(sources))
        conn.execute("UPDATE jobs SET all_sources = ? WHERE id = ?", (first["all_sources"], first["id"]))
        conn.execute("UPDATE jobs SET is_active = FALSE WHERE id = ?", (job["id"],))
        merged += 1
    conn.commit()
    conn.close()
    print(f"🔗 Merged {merged} duplicates")
    return {"merges_executed": merged}
