import json

import database
import export_feed


def test_export_holds_company_board_jobs_only_and_nothing_personal(tmp_path):
    board = {"title": "Software Engineer Intern", "company": "Acme", "location": "Austin, TX", "description": "Python",
             "apply_url": "https://boards.greenhouse.io/acme/jobs/1", "ats_provider": "greenhouse", "ats_board_key": "acme",
             "ats_job_id": "1", "date_posted": database.datetime.now().isoformat()}
    database.upsert_ats_job(board)
    database.insert_job({"title": "Data Science Intern", "company": "Other", "location": "Austin, TX",
                         "apply_url": "https://other.test", "source": "github_community"})
    out = tmp_path / "jobs.json"
    assert export_feed.export(out) == 1
    data = json.loads(out.read_text())
    assert data["boards_read"] == 0
    assert data["jobs"] == [{"title": "Software Engineer Intern", "company": "Acme", "location": "Austin, TX", "type": "SWE",
                             "level": "intern", "remote": False, "posted": board["date_posted"][:10], "url": board["apply_url"]}]
