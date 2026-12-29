"""
Employmentmaxxing — ATS Registry & Discovery Engine
Seeds, caches, validates, and discovers global Greenhouse and Workday ATS boards.
"""

import json
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from config import settings
from database import upsert_ats_board, get_ats_boards
from scrapers.adapters.greenhouse import validate_greenhouse_token, is_approved_host as is_greenhouse_approved_host
from scrapers.adapters.workday import parse_workday_url
from scrapers.adapters.lever import validate_lever_slug
from scrapers.adapters.ashby import validate_ashby_slug
from scrapers.adapters.bamboohr import validate_bamboohr_slug

DATA_DIR = Path(settings.data_dir)
BOARDS_FILE = DATA_DIR / "boards.json"
OVERRIDES_FILE = Path(settings.ats_overrides_file)

SLUG_PROVIDERS = {
    "greenhouse": (validate_greenhouse_token, "https://boards.greenhouse.io/{}"),
    "lever": (validate_lever_slug, "https://jobs.lever.co/{}"),
    "ashby": (validate_ashby_slug, "https://jobs.ashbyhq.com/{}"),
    "bamboohr": (validate_bamboohr_slug, "https://{}.bamboohr.com/careers"),
}


def discover_board_from_url(raw_url: str, company_name: str = "", source: str = "url_scraper") -> dict[str, Any] | None:
    """
    Parse an arbitrary ATS URL, validate it against host and character rules,
    and register it into SQLite database if valid.
    """
    if not raw_url:
        return None

    url = raw_url.strip()
    url_lower = url.lower()

    # 1. Greenhouse URL check
    if "greenhouse.io" in url_lower:
        try:
            parsed = urlparse(url)
            if not is_greenhouse_approved_host(url):
                return None
            path_parts = [p for p in parsed.path.strip("/").split("/") if p]
            token = None
            if "boards" in path_parts and len(path_parts) >= 2:
                idx = path_parts.index("boards")
                if idx + 1 < len(path_parts):
                    token = path_parts[idx + 1]
            elif path_parts:
                token = path_parts[0]

            if token and validate_greenhouse_token(token):
                clean_name = company_name or token.replace("-", " ").title()
                board_data = {
                    "provider": "greenhouse",
                    "board_key": token,
                    "company_name": clean_name,
                    "board_token": token,
                    "canonical_url": f"https://boards.greenhouse.io/{token}",
                    "discovery_source": source,
                }
                upsert_ats_board(board_data)
                return board_data
        except Exception:
            pass

    # 2. Workday URL check
    if "myworkdayjobs.com" in url_lower:
        parsed_wd = parse_workday_url(url)
        if parsed_wd:
            tenant = parsed_wd["tenant"]
            instance = parsed_wd["instance"]
            site = parsed_wd["site"]
            board_key = f"{tenant}_{site}"
            clean_name = company_name or tenant.replace("-", " ").title()

            board_data = {
                "provider": "workday",
                "board_key": board_key,
                "company_name": clean_name,
                "tenant": tenant,
                "instance": instance,
                "site": site,
                "canonical_url": parsed_wd["canonical_url"],
                "discovery_source": source,
            }
            upsert_ats_board(board_data)
            return board_data

    # 3. Lever URL check
    if "lever.co" in url_lower:
        try:
            parsed = urlparse(url)
            path_parts = [p for p in parsed.path.strip("/").split("/") if p]
            if path_parts:
                slug = path_parts[0]
                if validate_lever_slug(slug):
                    clean_name = company_name or slug.replace("-", " ").title()
                    board_data = {
                        "provider": "lever",
                        "board_key": slug,
                        "company_name": clean_name,
                        "board_token": slug,
                        "canonical_url": f"https://jobs.lever.co/{slug}",
                        "discovery_source": source,
                    }
                    upsert_ats_board(board_data)
                    return board_data
        except Exception:
            pass

    # 4. Ashby URL check
    if "ashbyhq.com" in url_lower:
        try:
            parsed = urlparse(url)
            path_parts = [p for p in parsed.path.strip("/").split("/") if p]
            if path_parts:
                slug = path_parts[0]
                if validate_ashby_slug(slug):
                    clean_name = company_name or slug.replace("-", " ").title()
                    board_data = {
                        "provider": "ashby",
                        "board_key": slug,
                        "company_name": clean_name,
                        "board_token": slug,
                        "canonical_url": f"https://jobs.ashbyhq.com/{slug}",
                        "discovery_source": source,
                    }
                    upsert_ats_board(board_data)
                    return board_data
        except Exception:
            pass

    # 5. BambooHR URL check
    if "bamboohr.com" in url_lower:
        try:
            parsed = urlparse(url)
            host_parts = parsed.netloc.lower().split(".")
            if len(host_parts) >= 3 and "bamboohr" in host_parts[-2]:
                slug = host_parts[0]
                if validate_bamboohr_slug(slug):
                    clean_name = company_name or slug.replace("-", " ").title()
                    board_data = {
                        "provider": "bamboohr",
                        "board_key": slug,
                        "company_name": clean_name,
                        "board_token": slug,
                        "canonical_url": f"https://{slug}.bamboohr.com/careers",
                        "discovery_source": source,
                    }
                    upsert_ats_board(board_data)
                    return board_data
        except Exception:
            pass

    return None


def _boards_in(path: Path, source: str) -> list[dict[str, Any]]:
    """Read a boards file: provider -> list of boards. A wrong entry is skipped, a wrong file is reported."""
    if not path.exists():
        return []
    try:
        listed = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as error:
        print(f"⚠️ {path.name} is not valid JSON: {error}")
        return []
    boards = []
    for provider, (is_valid, address) in SLUG_PROVIDERS.items():
        for item in listed.get(provider, []):
            key = item.get("board_token") or item.get("board_key") or ""
            if is_valid(key):
                boards.append({
                    "provider": provider,
                    "board_key": key,
                    "company_name": item.get("company_name") or key.replace("-", " ").title(),
                    "board_token": key,
                    "canonical_url": address.format(key),
                    "discovery_source": source,
                })
    for item in listed.get("workday", []):
        parsed = parse_workday_url(item.get("canonical_url", ""))
        if parsed:
            boards.append({
                "provider": "workday",
                "board_key": f"{parsed['tenant']}_{parsed['site']}",
                "company_name": item.get("company_name") or parsed["tenant"].title(),
                **parsed,
                "discovery_source": source,
            })
    return boards


def seed_default_registry():
    """Boards that ship with the project (data/boards.json), then your own (data/ats_overrides.json)."""
    for board in _boards_in(BOARDS_FILE, "seed_default") + _boards_in(OVERRIDES_FILE, "user_override"):
        upsert_ats_board(board)


def refresh_external_registry() -> dict[str, int]:
    """
    Refresh local ATS board registry.
    Retains previously discovered boards while seeding new ones.
    """
    seed_default_registry()
    boards = get_ats_boards()
    counts = {
        "total": len(boards),
        "greenhouse": 0,
        "workday": 0,
        "lever": 0,
        "ashby": 0,
        "bamboohr": 0,
    }
    for b in boards:
        p = b.get("provider")
        if p and p in counts:
            counts[p] += 1
        elif p:
            counts[p] = 1
    return counts
