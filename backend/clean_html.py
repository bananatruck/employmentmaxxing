"""Turns stored HTML into plain text, and drops stored jobs that the filters would no longer let in."""

import html
import re

from bs4 import BeautifulSoup

import database
from utils.intake import skip_reason


def strip_html(raw_text: str) -> str:
    """Completely strip all HTML tags and unescape entities."""
    if not raw_text:
        return ""

    text = html.unescape(raw_text)
    soup = BeautifulSoup(text, "html.parser")
    cleaned = soup.get_text(separator=" ", strip=True)
    return re.sub(r"\s+", " ", cleaned).strip()


def sanitize_all_jobs():
    """Sanitize all jobs in SQLite database."""
    conn = database.get_connection()
    jobs = conn.execute(
        """SELECT id, title, company, location, description, apply_url, experience_level, job_type FROM jobs
           WHERE id NOT IN (SELECT job_id FROM applications)"""
    ).fetchall()

    updated = 0
    deleted_invalid = 0

    for j in jobs:
        job_id = j["id"]
        title_raw = j["title"]
        company_raw = j["company"]
        location_raw = j["location"]
        desc_raw = j["description"]
        apply_url_raw = j["apply_url"]

        title = strip_html(title_raw)
        company = strip_html(company_raw)
        location = strip_html(location_raw)
        description = strip_html(desc_raw)

        if skip_reason({**dict(j), "title": title, "company": company, "location": location, "description": description}):
            conn.execute("DELETE FROM chance_scores WHERE job_id = ?", (job_id,))
            conn.execute("DELETE FROM job_analysis WHERE job_id = ?", (job_id,))
            conn.execute("DELETE FROM jobs WHERE id = ?", (job_id,))
            deleted_invalid += 1
            continue

        match = re.search(r"https?://[^\s<>\"\']+", apply_url_raw or "")
        apply_url = match.group(0).rstrip('">\'') if match else ""

        if not (apply_url and title and company):
            conn.execute("DELETE FROM chance_scores WHERE job_id = ?", (job_id,))
            conn.execute("DELETE FROM job_analysis WHERE job_id = ?", (job_id,))
            conn.execute("DELETE FROM jobs WHERE id = ?", (job_id,))
            deleted_invalid += 1
            continue

        conn.execute(
            """UPDATE jobs SET title = ?, company = ?, location = ?, description = ?, apply_url = ?
               WHERE id = ?""",
            (title, company, location, description, apply_url, job_id),
        )
        updated += 1

    conn.commit()
    conn.close()
    print(f"✅ Cleaned {updated} jobs. Dropped {deleted_invalid} that the filters leave out.")


if __name__ == "__main__":
    sanitize_all_jobs()
