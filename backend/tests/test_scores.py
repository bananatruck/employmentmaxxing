"""The match score is an estimate. It must not pretend to know what it does not."""

from analysis import chance_scorer, jd_parser

PROFILE = {"skills": ["Python"], "degree": "BS Computer Science", "graduation_year": 2028, "preferred_locations": [], "open_to_remote": True}


def job(**over):
    return {
        "id": "1", "title": "Software Engineer Intern", "company": "Acme", "location": "Austin, TX", "is_remote": False,
        "experience_level": "intern", "required_skills": ["Python", "Go"], "preferred_skills": [], "education_required": "", **over,
    }


def test_factors_nobody_knows_are_left_out():
    score = chance_scorer.score_job(job(), PROFILE)
    assert score["skill_match_pct"] == 50
    assert score["ai_assessment"] is None  # no key
    assert score["preferred_skill_pct"] is None  # none listed
    assert score["location_fit"] is None  # no place asked for


def test_a_posting_without_skills_says_so():
    score = chance_scorer.score_job(job(required_skills=[]), PROFILE)
    assert score["skill_match_pct"] is None
    assert "no skills" in score["honest_take"].lower()


def test_a_better_match_scores_higher():
    low = chance_scorer.score_job(job(required_skills=["Go", "Rust"]), PROFILE)["overall_score"]
    high = chance_scorer.score_job(job(required_skills=["Python"]), PROFILE)["overall_score"]
    assert high > low


def test_gemini_is_asked_about_a_limited_number_of_jobs(monkeypatch):
    asked = []
    monkeypatch.setattr(jd_parser, "analyze_job_with_ai", lambda j: asked.append(j) or {"required_skills": ["Python"]})
    monkeypatch.setattr(jd_parser.settings, "gemini_api_key", "test")
    monkeypatch.setattr(jd_parser.settings, "gemini_jobs_per_run", 2)
    monkeypatch.setattr(jd_parser, "get_unanalyzed_jobs", lambda limit=-1: [job(id=str(n), description="x") for n in range(5)])
    monkeypatch.setattr(jd_parser, "save_analysis", lambda *a: None)
    stats = jd_parser.run_analysis_pipeline()
    assert (stats["ai_analyzed"], stats["regex_analyzed"]) == (2, 3)


def test_one_gemini_failure_stops_the_asking(monkeypatch):
    asked = []

    def fail(j):
        asked.append(j)
        raise RuntimeError("quota")

    monkeypatch.setattr(jd_parser, "analyze_job_with_ai", fail)
    monkeypatch.setattr(jd_parser.settings, "gemini_api_key", "test")
    monkeypatch.setattr(jd_parser, "get_unanalyzed_jobs", lambda limit=-1: [job(id=str(n), description="x") for n in range(5)])
    monkeypatch.setattr(jd_parser, "save_analysis", lambda *a: None)
    stats = jd_parser.run_analysis_pipeline()
    assert (len(asked), stats["regex_analyzed"]) == (1, 5)
