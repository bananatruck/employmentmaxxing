"""The one profile that jobs are scored against. It is empty until you fill it in."""

from fastapi import APIRouter, BackgroundTasks
from pydantic import BaseModel, Field

import database
from analysis.chance_scorer import run_scoring_pipeline
from analysis.skill_taxonomy import get_all_known_skills

router = APIRouter(prefix="/api/profile", tags=["Profile"])


class ProfileSchema(BaseModel):
    name: str = ""
    university: str = ""
    graduation_year: int = 2027
    degree: str = "BS Computer Science"
    gpa_range: str = ""
    skills: list[str] = Field(default_factory=list)
    projects: list[dict] = Field(default_factory=list)
    preferred_locations: list[str] = Field(default_factory=list)
    open_to_remote: bool = True
    target_roles: list[str] = Field(default_factory=lambda: ["AI/ML", "SWE", "Quantum"])
    additional_context: str = ""


@router.get("")
def get_user_profile():
    return database.get_profile()


@router.get("/skills")
def get_known_skills() -> list[str]:
    return get_all_known_skills()


@router.post("")
def update_user_profile(profile: ProfileSchema, background_tasks: BackgroundTasks):
    """Save the profile and score every job again with it."""
    database.save_profile(profile.model_dump())
    database.clear_scores()
    background_tasks.add_task(run_scoring_pipeline, limit=5000)
    return {"status": "success"}
