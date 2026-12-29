"""
Verification script testing Employmentmaxxing FastAPI server endpoints & static assets using FastAPI TestClient.
"""

import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

from fastapi.testclient import TestClient
import database
from main import app

client = TestClient(app)


def test_health_endpoint():
    resp = client.get("/health")
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "healthy"
    assert data["app"] == "Employmentmaxxing"


def test_root_index_html():
    resp = client.get("/")
    assert resp.status_code == 200
    assert "<title>Employmentmaxxing" in resp.text


def test_static_assets():
    css_resp = client.get("/static/css/style.css")
    assert css_resp.status_code == 200
    assert "#010101" in css_resp.text or "font-family" in css_resp.text

    js_resp = client.get("/static/js/app.js")
    assert js_resp.status_code == 200
    assert "class" in js_resp.text or "document" in js_resp.text or "import" in js_resp.text


def test_jobs_api():
    resp = client.get("/api/jobs?limit=10")
    assert resp.status_code == 200
    data = resp.json()
    assert "jobs" in data
    assert "total" in data
    assert len(data["jobs"]) <= 10


def test_jobs_api_filtering():
    resp = client.get("/api/jobs?job_types=AI/ML&limit=5")
    assert resp.status_code == 200
    data = resp.json()
    for job in data["jobs"]:
        assert job["job_type"] == "AI/ML"


def test_scrape_status_api():
    resp = client.get("/api/scrape/status")
    assert resp.status_code == 200
    data = resp.json()
    assert "boards_summary" in data
    assert "jobs_summary" in data


def add_job(**over):
    job = {
        "title": "Software Engineering Intern", "company": "Acme", "location": "Austin, TX",
        "description": "Python and PostgreSQL.", "apply_url": "https://acme.example/jobs/1", "source": "test",
        "experience_level": "intern", "job_type": "SWE", **over,
    }
    assert database.insert_job(job)
    return client.get("/api/jobs").json()["jobs"][0]["id"]


def test_scrape_trigger_runs_the_whole_update_once(monkeypatch):
    runs = []
    monkeypatch.setattr("routes.scrape.run_full_pipeline", lambda: runs.append(1))
    assert client.post("/api/scrape/trigger").status_code == 202
    assert runs == [1]
    database.acquire_ats_run_lock("test")
    assert client.post("/api/scrape/trigger").status_code == 409


def test_a_new_install_knows_nothing_about_you():
    profile = client.get("/api/profile").json()
    assert (profile["name"], profile["skills"]) == ("", [])


def test_saving_the_profile_scores_jobs_again():
    from analysis.jd_parser import run_analysis_pipeline

    job_id = add_job()
    run_analysis_pipeline()

    def score():
        return client.get(f"/api/jobs/{job_id}").json()["skill_match_pct"]

    client.post("/api/profile", json={"skills": ["Python"]})
    assert score() == 50
    client.post("/api/profile", json={"skills": ["Python", "PostgreSQL"]})
    assert score() == 100


def test_applications_crud():
    job_id = add_job()
    app_id = client.post("/api/applications", json={"job_id": job_id, "status": "applied"}).json()["id"]
    assert client.patch(f"/api/applications/{app_id}", json={"status": "screening"}).status_code == 200
    assert client.get("/api/applications").json()[0]["status"] == "screening"
    client.delete(f"/api/applications/{app_id}")
    assert client.get("/api/applications").json() == []


def test_cleaning_never_drops_a_job_you_are_tracking():
    from clean_html import sanitize_all_jobs

    job_id = add_job()
    conn = database.get_connection()
    conn.execute("UPDATE jobs SET title = 'Senior Software Engineer', experience_level = 'full_time'")
    conn.commit()
    conn.close()
    client.post("/api/applications", json={"job_id": job_id})
    sanitize_all_jobs()
    assert client.get("/api/applications").json()[0]["title"] == "Senior Software Engineer"


def test_other_websites_cannot_read_the_api():
    answer = client.get("/api/applications", headers={"Origin": "https://evil.example"})
    assert "access-control-allow-origin" not in answer.headers


def test_analytics_api():
    resp = client.get("/api/analytics")
    assert resp.status_code == 200
    data = resp.json()
    assert "total_jobs" in data
    assert "total_scored" in data
    assert "jobs_by_type" in data


def test_the_app_loads_nothing_from_other_websites():
    import re

    frontend = BASE_DIR.parent / "frontend"
    for file in [f for f in frontend.rglob("*") if f.suffix in (".html", ".js", ".css")]:
        text = file.read_text(encoding="utf-8")
        assert not re.search(r"https?://(?!www\.w3\.org)", text), file.name
        for name in re.findall(r"""(?:src|href)="(/static/[^"$]+)"|from '(\.[^']+)'""", text):
            path = frontend / name[0].removeprefix("/static/") if name[0] else file.parent / name[1]
            assert path.is_file(), f"{file.name} asks for {path}"


def test_only_one_update_runs_at_a_time(monkeypatch):
    import scheduler

    inside = []
    monkeypatch.setattr(scheduler, "_update", lambda: inside.append(client.get("/api/scrape/status").json()["is_running"]) or scheduler.run_full_pipeline())
    scheduler.run_full_pipeline()
    assert inside == [True]
    assert client.get("/api/scrape/status").json()["is_running"] is False
