"""Client for the public HeadHunter vacancies API (https://api.hh.ru)."""
from datetime import datetime
from typing import Any

import httpx

HH_API_URL = "https://api.hh.ru/vacancies"
# HH asks API clients to identify themselves via User-Agent.
USER_AGENT = "jobs-aggregator/1.0 (portfolio project)"
MAX_PER_PAGE = 100


def _parse_salary(
    salary: dict[str, Any] | None,
) -> tuple[int | None, int | None, str | None]:
    if not salary:
        return None, None, None
    return salary.get("from"), salary.get("to"), salary.get("currency")


def _parse_published_at(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        return datetime.fromisoformat(value)
    except ValueError:
        return None


def _normalize(item: dict[str, Any], query: str) -> dict[str, Any]:
    salary_from, salary_to, currency = _parse_salary(item.get("salary"))
    return {
        "id": int(item["id"]),
        "title": item.get("name") or "",
        "employer": (item.get("employer") or {}).get("name") or "—",
        "salary_from": salary_from,
        "salary_to": salary_to,
        "currency": currency,
        "area": (item.get("area") or {}).get("name"),
        "url": item.get("alternate_url") or "",
        "published_at": _parse_published_at(item.get("published_at")),
        "query": query,
    }


def search(query: str, area: str, per_page: int = 50) -> list[dict[str, Any]]:
    """Search vacancies on HH and return a list of normalized dicts."""
    params = {
        "text": query,
        "area": area,
        "per_page": min(per_page, MAX_PER_PAGE),
        "page": 0,
    }
    with httpx.Client(timeout=15.0, headers={"User-Agent": USER_AGENT}) as client:
        response = client.get(HH_API_URL, params=params)
        response.raise_for_status()
        payload = response.json()
    return [_normalize(item, query) for item in payload.get("items", [])]
