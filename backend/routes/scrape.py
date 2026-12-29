"""
Employmentmaxxing — Scrape Control & ATS Status API Routes
Provides endpoints for triggering manual ATS scans and querying coverage telemetry.
"""

from typing import Any
from fastapi import APIRouter, BackgroundTasks, HTTPException, status

import database
from database import is_ats_run_locked
from config import settings
from scheduler import is_running, run_full_pipeline

router = APIRouter(prefix="/api/scrape", tags=["Scrape Controls"])


@router.post("/trigger", status_code=status.HTTP_202_ACCEPTED)
def trigger_manual_scrape(background_tasks: BackgroundTasks):
    """Run the whole update now, the same one the schedule runs. 409 when one is under way."""
    if is_running() or is_ats_run_locked().get("is_locked"):
        raise HTTPException(status.HTTP_409_CONFLICT, "An update is already running.")
    background_tasks.add_task(run_full_pipeline)
    return {"status": "accepted"}


@router.get("/status")
def get_scrape_status() -> dict[str, Any]:
    """Retrieve complete coverage telemetry, active board counts, and crawl lock status."""
    coverage = database.get_ats_coverage_stats()
    return {
        "status": "ok",
        "run_lock": coverage.get("run_lock", {}),
        "is_running": is_running() or bool(coverage.get("run_lock", {}).get("is_locked")),
        "interval_hours": settings.scrape_interval_hours,
        "uses_gemini": bool(settings.gemini_api_key),
        "boards_summary": {
            "total": coverage.get("boards_total", 0),
            "active": coverage.get("boards_active", 0),
            "failing": coverage.get("boards_failing", 0),
        },
        "jobs_summary": {
            "active_ats_jobs": coverage.get("active_ats_jobs", 0),
            "closed_ats_jobs": coverage.get("closed_ats_jobs", 0),
        },
        "by_provider": coverage.get("by_provider", {}),
        "last_complete_coverage_time": coverage.get("last_complete_coverage_time"),
    }
