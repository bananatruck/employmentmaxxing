"""Reads the newest "Ask HN: Who is hiring?" thread through the public Algolia API for Hacker News."""

import html
import re

import httpx

from analysis.classify import classify_job_type, detect_experience_level, is_remote
from database import generate_job_id, insert_job, log_scrape_end, log_scrape_start
from scrapers.http import client
from utils.us_location import is_us_location, names_us_place

SEARCH_URL = "https://hn.algolia.com/api/v1/search_by_date"
ITEM_URL = "https://news.ycombinator.com/item?id="


def _search(**params) -> dict:
    page = client.get(SEARCH_URL, params=params)
    page.raise_for_status()
    return page.json()


def find_latest_thread() -> dict | None:
    """whoishiring posts three threads a month. This is the one where companies post jobs."""
    for story in _search(tags="story,author_whoishiring", hitsPerPage=12).get("hits", []):
        if "who is hiring" in story.get("title", "").lower():
            return story
    return None


def parse_comment(comment: dict) -> dict | None:
    """Posts open with a line such as "Acme | Backend Engineer | Austin, TX | Onsite"."""
    lines = html.unescape(re.sub(r"<[^>]+>", " ", (comment.get("comment_text") or "").replace("<p>", "\n"))).strip()
    parts = [re.sub(r"\s+", " ", part).strip() for part in lines.split("\n")[0].split("|")]
    if len(parts) < 2:
        return None
    company = re.sub(r"\(?\s*https?://\S+\s*\)?|\(\s*\)", "", parts[0]).strip()[:100]
    if len(company) < 2:
        return None
    location = next((part for part in parts[1:] if names_us_place(part)), "")
    if not location:  # another country, or remote
        location = next((part for part in parts[1:] if "remote" in part.lower() or not is_us_location(part)), "")
    title = " | ".join([part for part in parts[1:] if part and part != location][:3])[:200] or "See the post"
    description = re.sub(r"\s+", " ", lines)
    level = detect_experience_level(title)
    return {
        "id": generate_job_id(company, title, "hn"),
        "title": title,
        "company": company,
        "location": location,
        "is_remote": is_remote(" ".join(parts), location),
        "description": description[:5000],
        "apply_url": f"{ITEM_URL}{comment.get('objectID', '')}",
        "date_posted": comment.get("created_at", ""),
        "source": "hackernews",
        "experience_level": level if level != "full_time" else detect_experience_level(description),
        "job_type": classify_job_type(title) if classify_job_type(title) != "Other" else classify_job_type(description),
        "raw_data": {"hn_id": comment.get("objectID")},
    }


def run_hn_scrape() -> dict:
    log_id = log_scrape_start("hackernews")
    stats = {"jobs_found": 0, "jobs_new": 0, "jobs_duplicate": 0, "errors": []}
    try:
        thread = find_latest_thread()
        if not thread:
            raise LookupError("no hiring thread found")
        posts, page, pages = [], 0, 1
        while page < pages:
            found = _search(tags=f"comment,story_{thread['objectID']}", hitsPerPage=100, page=page)
            posts += [c for c in found.get("hits", []) if str(c.get("parent_id")) == str(thread["objectID"])]
            pages = min(found.get("nbPages", 1), 10)
            page += 1
        jobs = [job for job in map(parse_comment, posts) if job]
        stats["jobs_found"] = len(jobs)
        stats["jobs_new"] = sum(insert_job(job) for job in jobs)
        stats["jobs_duplicate"] = len(jobs) - stats["jobs_new"]
        print(f"📰 {thread['title']}: {len(posts)} posts, {stats['jobs_new']} new to you")
    except (httpx.HTTPError, LookupError) as error:
        stats["errors"].append(str(error))
        print(f"❌ Hacker News: {error}")
    log_scrape_end(log_id, stats["jobs_found"], stats["jobs_new"], stats["jobs_duplicate"], stats["errors"])
    return stats
