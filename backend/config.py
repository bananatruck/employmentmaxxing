"""
Employmentmaxxing — Configuration
Central settings loaded from environment / .env files.
"""

from pathlib import Path
from typing import List
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = BASE_DIR.parent


class Settings(BaseSettings):
    """Application settings loaded from .env or environment variables."""

    # ── App ───────────────────────────────────────────────────────────
    app_name: str = "Employmentmaxxing"
    debug: bool = False
    host: str = "127.0.0.1"  # there is no login, so only this computer can reach it
    port: int = 8000

    # ── Database ──────────────────────────────────────────────────────
    db_path: str = str(BASE_DIR / "employmentmaxxing.db")

    # ── Gemini AI ─────────────────────────────────────────────────────
    gemini_api_key: str = ""
    gemini_model: str = "gemini-3.8-flash"
    gemini_jobs_per_run: int = 50  # the rest are read with plain rules

    # ── Scraping Schedule ─────────────────────────────────────────────
    scrape_interval_hours: int = 6
    scrape_max_results_per_query: int = 300
    scrape_delay_seconds: float = 2.0  # Delay between queries (rate limiting)

    # ── Search Queries ────────────────────────────────────────────────
    search_queries: List[str] = Field(
        default_factory=lambda: [
            "AI ML intern",
            "machine learning internship",
            "software engineer intern",
            "software engineering co-op",
            "AI research intern",
            "deep learning internship",
            "quantum computing intern",
            "computer science intern 2027",
            "NLP intern",
            "computer vision intern",
            "data science intern",
            "MLOps intern",
            "software engineer",
            "software development engineer",
            "backend engineer",
            "frontend engineer",
            "full stack engineer",
            "data engineer",
            "data analyst",
            "machine learning engineer",
            "AI engineer",
            "computer vision engineer",
            "NLP engineer",
            "AI/ML intern",
            "backend engineer intern",
            "frontend engineer intern",
            "full stack engineer intern",
            "data engineer intern",
            "data analyst intern",
            "machine learning engineer intern",
            "AI engineer intern",
            "computer vision engineer intern",
            "NLP engineer intern",
            "AI/ML engineer",
            "research intern",
            "R&D intern",
            "applied science intern",
        ]
    )

    # ── Target Locations ──────────────────────────────────────────────
    search_locations: List[str] = Field(
        default_factory=lambda: ["United States"]
    )

    # ── GitHub Repos to Monitor ───────────────────────────────────────
    github_repos: List[str] = Field(
        default_factory=lambda: [
            "speedyapply/2027-AI-College-Jobs",
            "speedyapply/2027-SWE-College-Jobs",
            "vanshb03/Summer2027-Internships",
            "SimplifyJobs/Summer2027-Internships",
            "SimplifyJobs/New-Grad-Positions",
            "vanshb03/New-Grad-2027",
        ]
    )

    # ── Frontend & Data Paths ──────────────────────────────────────────
    frontend_dir: str = str(PROJECT_ROOT / "frontend")
    data_dir: str = str(BASE_DIR / "data")
    ats_cache_file: str = str(BASE_DIR / "data" / "external_boards_cache.json")
    ats_overrides_file: str = str(BASE_DIR / "data" / "ats_overrides.json")

    # ── ATS Discovery & Crawler Settings ──────────────────────────────
    # How fast it asks and what it may ask for is decided in scrapers/http.py.
    ats_workday_max_pages: int = 15
    ats_workday_max_jobs: int = 100
    ats_enabled_providers: List[str] = Field(
        default_factory=lambda: ["greenhouse", "lever", "ashby", "workday", "bamboohr"]
    )

    # ── What to leave out ─────────────────────────────────────────────
    exclude_defense: bool = True  # defence contractors, see utils/exclusion_filter.py
    exclude_citizenship_required: bool = True  # jobs that need US citizenship or a clearance

    max_years_experience: int = 2  # full-time jobs that ask for more, or do not say, are left out
    max_posting_age_days: int = 60  # older rows on GitHub lists are not read

    # ── LinkedIn, Indeed and others through JobSpy ────────────────────
    jobspy_enabled: bool = False  # see scrapers/jobspy_scraper.py before turning this on

    model_config = SettingsConfigDict(
        env_file=(str(BASE_DIR / ".env"), str(PROJECT_ROOT / ".env")),
        env_file_encoding="utf-8",
        extra="ignore",
    )


settings = Settings()

