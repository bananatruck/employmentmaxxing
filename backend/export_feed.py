"""
Writes the open jobs from company boards to a JSON file, for a page without a server.

    python export_feed.py ../site/jobs.json

Only facts and the link to the company's own posting go in: no posting text, nothing
from other people's lists, and nothing about you.
"""

import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import database


def export(path: Path) -> int:
    conn = database.get_connection()
    rows = conn.execute(
        """SELECT title, company, location, job_type AS type, experience_level AS level, is_remote AS remote,
                  date_posted AS posted, apply_url AS url
           FROM jobs WHERE is_active = TRUE AND ats_provider IS NOT NULL ORDER BY date_posted DESC, company, title"""
    ).fetchall()
    boards = conn.execute("SELECT COUNT(*) FROM ats_boards WHERE last_successful_scan IS NOT NULL").fetchone()[0]
    conn.close()
    jobs = [{**dict(row), "remote": bool(row["remote"])} for row in rows]
    path.write_text(json.dumps(
        {"generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "boards_read": boards, "jobs": jobs},
        ensure_ascii=False, separators=(",", ":"),
    ), encoding="utf-8")
    return len(jobs)


if __name__ == "__main__":
    database.init_db()
    print(f"{export(Path(sys.argv[1]))} jobs written to {sys.argv[1]}")
