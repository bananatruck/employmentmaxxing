"""The sources beside company boards: GitHub lists and Hacker News, and what is let in."""

import time

import httpx
import pytest

import database
from scrapers import github_scraper, hn_scraper
from utils.intake import skip_reason, years_asked


def answer(monkeypatch, module, pages):
    """Serve fixed answers in place of the network. Anything else is a 404."""

    def handle(request):
        for part, body in pages.items():
            if part in str(request.url):
                return httpx.Response(200, json=body) if not isinstance(body, str) else httpx.Response(200, text=body)
        return httpx.Response(404)

    monkeypatch.setattr(module, "client", httpx.Client(transport=httpx.MockTransport(handle)))


def listing(**over):
    return {
        "company_name": "Acme", "title": "Software Engineer Intern", "url": "https://acme.test/jobs/1",
        "locations": ["Austin, TX"], "active": True, "is_visible": True, "category": "Software",
        "date_posted": time.time() - 86400, **over,
    }


def test_a_list_is_read_from_its_data_file(monkeypatch):
    answer(monkeypatch, github_scraper, {"listings.json": [
        listing(),
        listing(title="Closed Intern", active=False),
        listing(title="Hidden Intern", is_visible=False),
        listing(title="Old Intern", date_posted=time.time() - 400 * 86400),
    ]})
    jobs = github_scraper.read_list("someone/Summer2027-Internships")
    assert [job["title"] for job in jobs] == ["Software Engineer Intern"]
    assert jobs[0]["company"] == "Acme"
    assert jobs[0]["location"] == "Austin, TX"
    assert jobs[0]["experience_level"] == "intern"
    assert jobs[0]["date_posted"] == time.strftime("%Y-%m-%d", time.localtime(time.time() - 86400))


def test_a_new_grad_list_marks_its_jobs_new_grad(monkeypatch):
    answer(monkeypatch, github_scraper, {"listings.json": [listing(title="Software Engineer 1")]})
    assert github_scraper.read_list("someone/New-Grad-Positions")[0]["experience_level"] == "new_grad"


def test_a_list_without_a_data_file_is_read_from_its_table(monkeypatch):
    answer(monkeypatch, github_scraper, {"main/README.md": """
| Company | Position | Location | Salary | Posting | Age |
|---|---|---|---|---|---|
| <a href="https://acme.test"><strong>Acme</strong></a> | AI Engineer Intern | San Jose, CA | $55/hr | <a href="https://acme.test/jobs/2?utm_source=x"><img src="a.png" alt="Apply"/></a> | 5d |
"""})
    [job] = github_scraper.read_list("someone/2027-AI-College-Jobs")
    assert (job["company"], job["title"], job["apply_url"]) == ("Acme", "AI Engineer Intern", "https://acme.test/jobs/2")
    assert job["date_posted"] == time.strftime("%Y-%m-%d", time.localtime(time.time() - 5 * 86400))


def test_reading_a_list_does_not_add_company_boards(monkeypatch):
    answer(monkeypatch, github_scraper, {"listings.json": [listing(url="https://boards.greenhouse.io/acme/jobs/1")]})
    monkeypatch.setattr(github_scraper.settings, "github_repos", ["someone/Internships"])
    github_scraper.run_github_scrape()
    assert database.get_ats_boards() == []


def test_hacker_news_uses_the_newest_hiring_thread(monkeypatch):
    answer(monkeypatch, hn_scraper, {"author_whoishiring": {"hits": [
        {"objectID": "3", "title": "Ask HN: Who wants to be hired? (December 2026)"},
        {"objectID": "2", "title": "Ask HN: Who is hiring? (December 2026)"},
        {"objectID": "1", "title": "Ask HN: Who is hiring? (November 2026)"},
    ]}})
    assert hn_scraper.find_latest_thread()["objectID"] == "2"


def test_a_hacker_news_post_becomes_a_job():
    job = hn_scraper.parse_comment({
        "objectID": "9", "created_at": "2026-12-02T10:00:00Z", "author": "x",
        "comment_text": 'Acme (<a href="https:&#x2F;&#x2F;acme.test">https:&#x2F;&#x2F;acme.test</a>) | Backend Engineer Intern | Austin, TX | Onsite<p>Apply: '
                        '<a href="https:&#x2F;&#x2F;acme.test&#x2F;jobs">link</a>',
    })
    assert job["company"] == "Acme"
    assert "Backend Engineer Intern" in job["title"]
    assert job["location"] == "Austin, TX"
    assert job["apply_url"] == "https://news.ycombinator.com/item?id=9"
    assert job["experience_level"] == "intern"


@pytest.mark.parametrize("text, years", [
    ("2+ years of experience", 2),
    ("1-3 years of professional experience", 1),
    ("3+ years of software experience and 1+ year of Python experience", 3),
    ("a great place to work", None),
])
def test_years_asked(text, years):
    assert years_asked(text) == years


@pytest.mark.parametrize("title, description, reason", [
    ("Software Engineer Intern", "", None),
    ("Software Engineer, New Grad", "", None),
    ("Software Engineer", "Needs 1+ years of experience", None),
    ("Software Engineer", "<li><strong>4+ years</strong> of experience", "not_early_career"),
    ("Software Engineer", "We build tools", "not_early_career"),
    ("Senior Software Engineer", "1+ years of experience", "not_early_career"),
    ("Marketing Intern", "Our AI company", "not_tech"),
])
def test_only_early_career_tech_jobs_are_let_in(title, description, reason):
    job = {"title": title, "company": "Acme", "location": "Austin, TX", "description": description}
    assert skip_reason(job) == reason
    assert database.insert_job({**job, "apply_url": "https://acme.test/1"}) is (reason is None)


@pytest.mark.parametrize("title, category, kind", [
    ("Value Based Care Finance Intern", "AI/ML/Data", "Other"),
    ("Payment Analytics Intern", "AI/ML/Data", "Data Science"),
    ("Robotics Research Intern", "AI/ML/Data", "AI/ML"),
    ("Technology Intern", "Software", "SWE"),
])
def test_a_list_category_helps_only_when_the_title_agrees(monkeypatch, title, category, kind):
    answer(monkeypatch, github_scraper, {"listings.json": [listing(title=title, category=category)]})
    assert github_scraper.read_list("someone/Internships")[0]["job_type"] == kind


def test_a_job_taken_off_its_list_is_closed(monkeypatch):
    monkeypatch.setattr(github_scraper.settings, "github_repos", ["someone/Internships"])
    answer(monkeypatch, github_scraper, {"listings.json": [listing(), listing(title="Data Science Intern")]})
    github_scraper.run_github_scrape()
    answer(monkeypatch, github_scraper, {"listings.json": [listing()]})
    github_scraper.run_github_scrape()
    assert [job["title"] for job in database.get_jobs()[1]] == ["Software Engineer Intern"]


def test_nothing_is_closed_when_a_list_could_not_be_read(monkeypatch):
    monkeypatch.setattr(github_scraper.settings, "github_repos", ["someone/Internships"])
    answer(monkeypatch, github_scraper, {"listings.json": [listing()]})
    github_scraper.run_github_scrape()
    answer(monkeypatch, github_scraper, {})
    assert github_scraper.run_github_scrape()["errors"]
    assert database.get_jobs()[0] == 1


def test_a_job_put_back_on_its_list_opens_again(monkeypatch):
    monkeypatch.setattr(github_scraper.settings, "github_repos", ["someone/Internships"])
    both = [listing(), listing(title="Data Science Intern")]
    for rows in (both, both[:1], both):
        answer(monkeypatch, github_scraper, {"listings.json": rows})
        github_scraper.run_github_scrape()
    assert database.get_jobs()[0] == 2
