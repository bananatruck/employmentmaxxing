"""What the feed says must match what it shows: filters, totals and pages."""

from datetime import date, timedelta

from fastapi.testclient import TestClient

import database
from analysis import jd_parser
from main import app
from scrapers.deduplicator import deduplicate_jobs

api = TestClient(app)


def add(n, company="Acme", days_old=1, **over):
    job = {
        "title": f"Software Engineer Intern {n}", "company": company, "location": "Austin, TX",
        "description": "Python", "apply_url": f"https://acme.test/{n}", "source": "github_community",
        "date_posted": (date.today() - timedelta(days=days_old)).isoformat(), **over,
    }
    assert database.insert_job(job)
    return job


def test_totals_and_pages_follow_every_filter():
    for n in range(5):
        add(n, company="Stripe")
        add(n, company="Tiny Shop")
    page = api.get("/api/jobs", params={"known_only": True, "limit": 2, "offset": 4}).json()
    assert page["total"] == 5
    assert [job["company"] for job in page["jobs"]] == ["Stripe"]


def test_known_companies_match_whole_names():
    add(1, company="MetaMask")
    add(2, company="Meta Platforms")
    add(3, company="Meta")
    jobs = api.get("/api/jobs", params={"known_only": True}).json()["jobs"]
    assert {job["company"] for job in jobs} == {"Meta", "Meta Platforms"}


def test_old_postings_are_left_out():
    add(1, days_old=2)
    add(2, days_old=45)
    assert api.get("/api/jobs", params={"max_days_old": 30}).json()["total"] == 1
    assert api.get("/api/jobs", params={"max_days_old": 90}).json()["total"] == 2


def test_jobs_are_read_without_a_key_and_counted_as_such():
    add(1)
    stats = jd_parser.run_analysis_pipeline()
    assert (stats["ai_analyzed"], stats["regex_analyzed"]) == (0, 1)


def test_every_waiting_job_is_read_in_one_run():
    for n in range(60):
        add(n)
    assert jd_parser.run_analysis_pipeline()["regex_analyzed"] == 60


def test_engineer_one_and_two_are_different_jobs():
    add(0, title="Software Engineer I, New Grad")
    add(0, title="Software Engineer II, New Grad", source="hackernews", apply_url="https://acme.test/b")
    add(0, title="Software Engineer I - New Grad", source="hackernews", apply_url="https://acme.test/c")
    assert deduplicate_jobs()["merges_executed"] == 1
    titles = {job["title"] for job in api.get("/api/jobs").json()["jobs"]}
    assert "Software Engineer II, New Grad" in titles
    assert len(titles) == 2


def test_a_posting_without_a_date_says_so():
    add(1, date_posted="")
    [job] = api.get("/api/jobs").json()["jobs"]
    assert job["date_posted"] == ""


def test_two_rows_with_one_link_are_one_job():
    add(0, title="Data Science Intern", apply_url="https://acme.test/same")
    add(0, title="Summer Data Science Intern (2027)", apply_url="https://acme.test/same")
    assert deduplicate_jobs()["merges_executed"] == 1
    assert api.get("/api/jobs").json()["total"] == 1


def test_link_checks_move_on_to_links_not_seen_yet(monkeypatch):
    from scrapers import link_verifier

    for n in range(4):
        add(n)
    seen = []
    monkeypatch.setattr(link_verifier, "is_closed", lambda url: seen.append(url))
    link_verifier.verify_database_links(limit=2)
    link_verifier.verify_database_links(limit=2)
    assert len(set(seen)) == 4


def test_numbers_count_open_jobs_only():
    import database

    client = api
    add(1)
    add(2)
    client.post("/api/profile", json={"skills": ["Python"]})
    jd_parser.run_analysis_pipeline()
    client.post("/api/profile", json={"skills": ["Python"]})
    conn = database.get_connection()
    conn.execute("UPDATE jobs SET is_active = FALSE WHERE title LIKE '%1'")
    conn.commit()
    conn.close()
    numbers = client.get("/api/analytics").json()
    assert (numbers["total_jobs"], numbers["total_scored"], sum(numbers["score_distribution"].values())) == (1, 1, 1)
    assert numbers["top_skills"] == [["Python", 1]]
