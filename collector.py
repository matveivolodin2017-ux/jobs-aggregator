"""Collect vacancies from HH, persist them and detect newly appeared ones."""
from statistics import mean

from sqlalchemy import select
from sqlalchemy.orm import Session

from config import settings
from models import SearchSnapshot, Subscription, Vacancy
from parser import hh


def _average_salary(vacancies: list[dict]) -> float | None:
    # Rough metric: midpoints of any bounded salary, currencies are not converted.
    midpoints: list[float] = []
    for item in vacancies:
        bounds = [b for b in (item["salary_from"], item["salary_to"]) if b]
        if bounds:
            midpoints.append(mean(bounds))
    return round(mean(midpoints), 2) if midpoints else None


def collect_for_query(
    session: Session, query: str, area: str, per_page: int
) -> list[Vacancy]:
    """Fetch vacancies for a query, upsert them and return the newly added ones."""
    items = hh.search(query, area, per_page)

    incoming_ids = [item["id"] for item in items]
    existing_ids: set[int] = set()
    if incoming_ids:
        existing_ids = set(
            session.scalars(
                select(Vacancy.id).where(Vacancy.id.in_(incoming_ids))
            ).all()
        )

    new_vacancies: list[Vacancy] = []
    for item in items:
        if item["id"] in existing_ids:
            vacancy = session.get(Vacancy, item["id"])
            # Salary and title may change over a vacancy's lifetime.
            vacancy.title = item["title"]
            vacancy.salary_from = item["salary_from"]
            vacancy.salary_to = item["salary_to"]
            vacancy.currency = item["currency"]
        else:
            vacancy = Vacancy(**item)
            session.add(vacancy)
            new_vacancies.append(vacancy)

    session.add(
        SearchSnapshot(
            query=query,
            count=len(items),
            avg_salary=_average_salary(items),
        )
    )
    session.commit()
    return new_vacancies


def collect_subscriptions(
    session: Session,
) -> list[tuple[Subscription, list[Vacancy]]]:
    """Run collection for every active subscription.

    Returns pairs of (subscription, new vacancies matching its salary filter).
    """
    subscriptions = session.scalars(
        select(Subscription).where(Subscription.active.is_(True))
    ).all()

    results: list[tuple[Subscription, list[Vacancy]]] = []
    for subscription in subscriptions:
        new_vacancies = collect_for_query(
            session, subscription.query, subscription.area, settings.per_page
        )
        if subscription.min_salary:
            new_vacancies = [
                v
                for v in new_vacancies
                if (v.salary_from or v.salary_to or 0) >= subscription.min_salary
            ]
        results.append((subscription, new_vacancies))
    return results
