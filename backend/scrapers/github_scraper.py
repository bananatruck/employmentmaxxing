"""
Reads internship and new grad lists that students keep on GitHub.

Two of the maintainers publish their list as a data file, .github/scripts/listings.json.
The others only have a table in the README.
"""

import re
import time
from datetime import date, datetime, timedelta
from urllib.parse import parse_qsl, urlencode, urlsplit

import httpx

from analysis.classify import classify_job_type, detect_experience_level, is_remote
from config import settings
from database import close_unlisted, generate_job_id, insert_job, log_scrape_end, log_scrape_start
from scrapers.http import client

RAW_BASE = "https://raw.githubusercontent.com"
DATA_WORDS = re.compile(r"data|analy|statist|insight", re.IGNORECASE)
AI_WORDS = re.compile(r"research|robot|algorithm|scien|autonom|model", re.IGNORECASE)
TRACKING = ("utm_", "ref", "gh_src", "source", "subscriber")


def _get(repo: str, path: str) -> httpx.Response | None:
    for branch in ("dev", "main", "master"):
        page = client.get(f"{RAW_BASE}/{repo}/{branch}/{path}")
        if page.status_code == 200:
            return page
    return None


def _text(cell: str) -> str:
    """A table cell without its HTML and markdown."""
    cell = re.sub(r"<br\s*/?>", "; ", cell)
    cell = re.sub(r"<[^>]+>", " ", cell)
    cell = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", cell).replace("**", "")
    return re.sub(r"\s+", " ", cell).strip()


def _link(cell: str) -> str:
    found = re.search(r'href=["\'](https?://[^"\']+)|\]\((https?://[^)]+)\)|(https?://[^\s<>"]+)', cell)
    return _without_tracking(next(filter(None, found.groups()))) if found else ""


def _without_tracking(url: str) -> str:
    parts = urlsplit(url)
    kept = [(key, value) for key, value in parse_qsl(parts.query) if not key.lower().startswith(TRACKING)]
    return parts._replace(query=urlencode(kept)).geturl()


def _kind(title: str, category: str) -> str:
    """The title decides. The list's own category fills in only where the title fits it."""
    kind = classify_job_type(title)
    if kind == "Other" and category.startswith("Software"):
        return "SWE"
    if kind == "Other" and category == "AI/ML/Data":
        return "Data Science" if DATA_WORDS.search(title) else "AI/ML" if AI_WORDS.search(title) else "Other"
    return kind


def _job(repo: str, company: str, title: str, location: str, url: str, posted: str, category: str = "") -> dict:
    level = detect_experience_level(title)
    if level == "full_time":  # the list says what the title does not
        level = "new_grad" if "new-grad" in repo.lower() else "intern" if "intern" in repo.lower() else level
    return {
        "id": generate_job_id(company, title, location),
        "title": title,
        "company": company,
        "location": location or "United States",
        "is_remote": is_remote(title, location),
        "description": "",
        "apply_url": url,
        "date_posted": posted,
        "source": "github_community",
        "experience_level": level,
        "job_type": _kind(title, category),
        "raw_data": {"repo": repo},
    }


def _from_data(repo: str, rows: list[dict]) -> list[dict]:
    oldest = time.time() - settings.max_posting_age_days * 86400
    return [
        _job(
            repo, row["company_name"].strip(), row["title"].strip(), "; ".join(row.get("locations") or []),
            _without_tracking(row["url"]), datetime.fromtimestamp(row["date_posted"]).date().isoformat(),
            row.get("category") or "",
        )
        for row in rows
        if row.get("active") and row.get("is_visible", True) and row.get("url") and row["date_posted"] >= oldest
    ]


def _from_table(repo: str, readme: str) -> list[dict]:
    jobs: list[dict] = []
    columns: list[str] = []
    for line in readme.splitlines():
        line = line.strip()
        if not line.startswith("|"):
            columns = []
            continue
        cells = [cell.strip() for cell in line.strip("|").split("|")]
        if not columns:
            columns = [cell.lower() for cell in cells]
            continue
        if set(line) <= set("|-: "):
            continue
        row = dict(zip(columns, cells))
        title = _text(row.get("position") or row.get("role") or "")
        url = _link(row.get("posting") or row.get("application/link") or row.get("link") or "")
        company = _text(row.get("company", ""))
        age = re.fullmatch(r"(\d+)d", row.get("age", ""))
        if company == "↳" and jobs:
            company = jobs[-1]["company"]
        if not (company and title and url) or (age and int(age[1]) > settings.max_posting_age_days):
            continue
        posted = (date.today() - timedelta(days=int(age[1]))).isoformat() if age else ""
        jobs.append(_job(repo, company, title, _text(row.get("location", "")), url, posted))
    return jobs


def read_list(repo: str) -> list[dict]:
    """Open, recent jobs on one list."""
    data = _get(repo, ".github/scripts/listings.json")
    if data:
        return _from_data(repo, data.json())
    readme = _get(repo, "README.md")
    if not readme:
        raise LookupError(f"{repo} has no list")
    return _from_table(repo, readme.text)


def run_github_scrape() -> dict:
    log_id = log_scrape_start("github_community")
    stats = {"jobs_found": 0, "jobs_new": 0, "jobs_duplicate": 0, "errors": []}
    listed: set[str] = set()
    for repo in settings.github_repos:
        try:
            jobs = read_list(repo)
        except (httpx.HTTPError, LookupError, ValueError, KeyError) as error:
            stats["errors"].append(f"{repo}: {error}")
            print(f"❌ {repo}: {error}")
            continue
        listed |= {job["id"] for job in jobs}
        new = sum(insert_job(job) for job in jobs)
        stats["jobs_found"] += len(jobs)
        stats["jobs_new"] += new
        stats["jobs_duplicate"] += len(jobs) - new
        print(f"🐙 {repo}: {len(jobs)} open jobs, {new} new to you")
    if not stats["errors"]:
        close_unlisted("github_community", listed)
    log_scrape_end(log_id, stats["jobs_found"], stats["jobs_new"], stats["jobs_duplicate"], stats["errors"])
    return stats
