"""The job feed and one job's details."""

import json
from typing import Literal

from fastapi import APIRouter, HTTPException, Query

import database

router = APIRouter(prefix="/api/jobs", tags=["Jobs"])


def _list(text: str | None) -> list[str]:
    return [part.strip() for part in (text or "").split(",") if part.strip()]


@router.get("")
def list_jobs(
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    known_only: bool = Query(False, description="Only the companies in data/known_companies.json"),
    job_types: str | None = Query(None, description="Comma-separated: AI/ML,SWE,Quantum,Data Science"),
    experience_levels: str | None = Query(None, description="Comma-separated: intern,co-op,new_grad,full_time"),
    min_score: int | None = None,
    source: str | None = None,
    search: str | None = None,
    max_days_old: int = Query(30, ge=0, description="How many days ago it was posted at most"),
    sort_by: Literal["highest_match", "earliest_release", "date_scraped", "company"] = "earliest_release",
    ats_provider: str | None = Query(None, description="greenhouse, lever, ashby, workday or bamboohr"),
    ats_board_key: str | None = None,
):
    total, jobs = database.get_jobs(
        limit=limit, offset=offset, known_only=known_only, job_types=_list(job_types),
        experience_levels=_list(experience_levels), min_score=min_score, source=source, search=search,
        max_days_old=max_days_old, sort_by=sort_by, ats_provider=ats_provider, ats_board_key=ats_board_key,
    )
    for job in jobs:
        job["all_sources"] = json.loads(job["all_sources"] or "[]")
    return {"total": total, "count": len(jobs), "offset": offset, "limit": limit, "jobs": jobs}


@router.get("/{job_id}")
def get_job_detail(job_id: str):
    """Get complete job details."""
    job = database.get_job_by_id(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")

    json_fields = [
        "all_sources", "required_skills", "preferred_skills", "tech_stack",
        "red_flags", "green_flags", "improvement_tips"
    ]
    for field in json_fields:
        if isinstance(job.get(field), str):
            try:
                job[field] = json.loads(job[field])
            except (json.JSONDecodeError, TypeError):
                job[field] = []

    return job
