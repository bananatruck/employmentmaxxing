"""Runs the whole update every few hours: collect, clean, check links, merge, read, score."""

from datetime import datetime

from apscheduler.schedulers.background import BackgroundScheduler

from analysis.chance_scorer import run_scoring_pipeline
from analysis.jd_parser import run_analysis_pipeline
from clean_html import sanitize_all_jobs
from config import settings
from scrapers.ats_engine import run_ats_scan_sync
from scrapers.deduplicator import deduplicate_jobs
from scrapers.github_scraper import run_github_scrape
from scrapers.hn_scraper import run_hn_scrape
from scrapers.link_verifier import verify_database_links
from scrapers.quantum_scraper import run_quantum_scrape

_scheduler: BackgroundScheduler | None = None


def run_full_pipeline() -> None:
    print(f"\n🚀 Update started {datetime.now():%Y-%m-%d %H:%M}")
    boards = run_ats_scan_sync()
    print(f"🏢 {boards.get('boards_success', 0)} company boards read, {boards.get('boards_failed', 0)} failed")
    run_github_scrape()
    run_quantum_scrape()
    run_hn_scrape()
    if settings.jobspy_enabled:
        from scrapers.jobspy_scraper import run_jobspy_scrape

        run_jobspy_scrape()
    sanitize_all_jobs()
    verify_database_links()
    deduplicate_jobs()
    run_analysis_pipeline(limit=2000)
    run_scoring_pipeline(limit=2000)
    print(f"✨ Update finished {datetime.now():%Y-%m-%d %H:%M}\n")


def start_scheduler() -> None:
    global _scheduler
    if _scheduler is None:
        _scheduler = BackgroundScheduler()
        _scheduler.add_job(run_full_pipeline, "interval", hours=settings.scrape_interval_hours, max_instances=1)
        _scheduler.start()


def stop_scheduler() -> None:
    global _scheduler
    if _scheduler:
        _scheduler.shutdown(wait=False)
        _scheduler = None
