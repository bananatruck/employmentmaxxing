"""
Reads every company board in the registry and keeps the jobs table in step.
Pacing, retries and robots.txt are handled by scrapers/http.py.
"""

import asyncio
from datetime import datetime
from typing import Any

import httpx
from config import settings
from database import (
    acquire_ats_run_lock,
    get_ats_boards,
    record_ats_checkpoint,
    reconcile_board_deactivations,
    release_ats_run_lock,
    update_ats_board_scan_status,
    upsert_ats_job,
)
from scrapers.adapters import (
    GreenhouseAdapter,
    WorkdayAdapter,
    LeverAdapter,
    AshbyAdapter,
    BambooHRAdapter,
)
from scrapers.http import async_client
from scrapers.registry import seed_default_registry

class ATSCrawlEngine:
    """Async engine managing multi-provider ATS crawlers with bounded concurrency."""

    def __init__(self):
        self.adapters = {
            "greenhouse": GreenhouseAdapter(),
            "workday": WorkdayAdapter(),
            "lever": LeverAdapter(),
            "ashby": AshbyAdapter(),
            "bamboohr": BambooHRAdapter(),
        }

    async def scan_single_board(self, board: dict[str, Any], client: httpx.AsyncClient) -> dict[str, Any]:
        """Scan a single ATS board, upsert postings, and reconcile deactivations if 100% successful."""
        provider = board["provider"]
        board_key = board["board_key"]
        adapter = self.adapters.get(provider)

        stats = {
            "provider": provider,
            "board_key": board_key,
            "jobs_found": 0,
            "jobs_new": 0,
            "jobs_updated": 0,
            "jobs_duplicate": 0,
            "jobs_deactivated": 0,
            "filtered_reasons": {},
            "success": False,
            "error": None,
        }

        if not adapter:
            stats["error"] = f"Unsupported provider {provider}"
            return stats

        record_ats_checkpoint(provider, board_key, status="running")

        try:
            raw_jobs = await adapter.fetch_board_jobs(board, client)
            stats["jobs_found"] = len(raw_jobs)

            current_scan_job_ids: list[str] = []

            for job_obj in raw_jobs:
                job_dict = job_obj.to_dict()
                ats_id = job_dict.get("ats_job_id") or job_dict.get("id")
                if ats_id:
                    current_scan_job_ids.append(ats_id)

                res = upsert_ats_job(job_dict)
                if res["inserted"]:
                    if res.get("is_new"):
                        stats["jobs_new"] += 1
                    elif res.get("is_updated"):
                        stats["jobs_updated"] += 1
                else:
                    reason = res.get("reason", "unknown")
                    if reason == "duplicate":
                        stats["jobs_duplicate"] += 1
                    else:
                        stats["filtered_reasons"][reason] = stats["filtered_reasons"].get(reason, 0) + 1

            # Deactivate missing listings ONLY on successful complete scan
            deactivated = reconcile_board_deactivations(provider, board_key, current_scan_job_ids)
            stats["jobs_deactivated"] = deactivated
            stats["success"] = True

            update_ats_board_scan_status(provider, board_key, success=True, job_count=stats["jobs_found"])
            record_ats_checkpoint(provider, board_key, status="completed", jobs_found=stats["jobs_found"])

        except Exception as e:  # one bad board must not stop the others
            err_msg = str(e)
            stats["error"] = err_msg
            update_ats_board_scan_status(provider, board_key, success=False, error=err_msg)
            record_ats_checkpoint(provider, board_key, status="failed", error_message=err_msg)

        return stats


async def run_ats_incremental_scan(providers: list[str] | None = None) -> dict[str, Any]:
    """
    Run incremental ATS scan for target providers.
    Uses DB run lock to prevent concurrent executions.
    """
    if not acquire_ats_run_lock(locked_by="ats_engine"):
        return {
            "status": "already_running",
            "message": "An ATS scan is currently in progress",
            "summary": {},
        }

    try:
        seed_default_registry()
        enabled = providers or settings.ats_enabled_providers

        all_boards = []
        for p in enabled:
            all_boards.extend(get_ats_boards(provider=p, status=None))

        engine = ATSCrawlEngine()

        total_stats = {
            "status": "completed",
            "started_at": datetime.now().isoformat(),
            "completed_at": None,
            "boards_scanned": 0,
            "boards_success": 0,
            "boards_failed": 0,
            "jobs_found": 0,
            "jobs_new": 0,
            "jobs_updated": 0,
            "jobs_duplicate": 0,
            "jobs_deactivated": 0,
            "filtered_reasons": {},
            "errors": [],
        }

        async with async_client() as client:
            # One line per server. Greenhouse, Lever and Ashby each serve every board
            # from one address; Workday and BambooHR give each company its own.
            lines: dict[str, list[dict[str, Any]]] = {}
            for board in all_boards:
                own_server = board["provider"] in ("workday", "bamboohr")
                lines.setdefault(board["board_key"] if own_server else board["provider"], []).append(board)

            async def scan(line: list[dict[str, Any]]) -> list[dict[str, Any]]:
                return [await engine.scan_single_board(board, client) for board in line]

            results = [result for line in await asyncio.gather(*map(scan, lines.values())) for result in line]

            for res in results:
                total_stats["boards_scanned"] += 1
                if res["success"]:
                    total_stats["boards_success"] += 1
                else:
                    total_stats["boards_failed"] += 1
                    if res.get("error"):
                        total_stats["errors"].append(f"{res['provider']}/{res['board_key']}: {res['error']}")

                total_stats["jobs_found"] += res.get("jobs_found", 0)
                total_stats["jobs_new"] += res.get("jobs_new", 0)
                total_stats["jobs_updated"] += res.get("jobs_updated", 0)
                total_stats["jobs_duplicate"] += res.get("jobs_duplicate", 0)
                total_stats["jobs_deactivated"] += res.get("jobs_deactivated", 0)

                for r, count in res.get("filtered_reasons", {}).items():
                    total_stats["filtered_reasons"][r] = total_stats["filtered_reasons"].get(r, 0) + count

        total_stats["completed_at"] = datetime.now().isoformat()
        return total_stats

    finally:
        release_ats_run_lock()


def run_ats_scan_sync(providers: list[str] | None = None) -> dict[str, Any]:
    """Synchronous entry point for ATS scan execution."""
    return asyncio.run(run_ats_incremental_scan(providers=providers))
