"""FastAPI web UI for browsing collected vacancies and managing subscriptions."""
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated

from fastapi import Depends, FastAPI, Form, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from config import settings
from db import SessionLocal, init_db
from models import Subscription, Vacancy

BASE_DIR = Path(__file__).resolve().parent
PAGE_SIZE = 20

# NULL salaries are coalesced to 0 so unpaid listings sort last under DESC.
SORT_OPTIONS = {
    "date": Vacancy.published_at.desc().nulls_last(),
    "salary": func.coalesce(Vacancy.salary_from, Vacancy.salary_to, 0).desc(),
}


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    yield


app = FastAPI(title="Jobs Aggregator", lifespan=lifespan)
templates = Jinja2Templates(directory=str(BASE_DIR / "templates"))


def get_session():
    with SessionLocal() as session:
        yield session


@app.get("/", response_class=HTMLResponse)
def index(
    request: Request,
    session: Annotated[Session, Depends(get_session)],
    query: str = "",
    employer: str = "",
    area: str = "",
    min_salary: str = "",
    sort: str = "date",
    page: int = 1,
) -> HTMLResponse:
    page = max(page, 1)
    min_salary_value = int(min_salary) if min_salary.strip().isdigit() else None

    stmt = select(Vacancy)
    if query:
        stmt = stmt.where(Vacancy.title.ilike(f"%{query}%"))
    if employer:
        stmt = stmt.where(Vacancy.employer.ilike(f"%{employer}%"))
    if area:
        stmt = stmt.where(Vacancy.area.ilike(f"%{area}%"))
    if min_salary_value is not None:
        stmt = stmt.where(
            func.coalesce(Vacancy.salary_from, Vacancy.salary_to, 0) >= min_salary_value
        )

    total = session.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    order_by = SORT_OPTIONS.get(sort, SORT_OPTIONS["date"])
    vacancies = session.scalars(
        stmt.order_by(order_by, Vacancy.id.desc())
        .limit(PAGE_SIZE)
        .offset((page - 1) * PAGE_SIZE)
    ).all()

    subscriptions = session.scalars(
        select(Subscription).order_by(Subscription.id.desc())
    ).all()

    total_pages = max((total + PAGE_SIZE - 1) // PAGE_SIZE, 1)
    return templates.TemplateResponse(
        request,
        "index.html",
        {
            "vacancies": vacancies,
            "subscriptions": subscriptions,
            "total": total,
            "page": page,
            "total_pages": total_pages,
            "default_area": settings.hh_area,
            "filters": {
                "query": query,
                "employer": employer,
                "area": area,
                "min_salary": str(min_salary_value) if min_salary_value else "",
                "sort": sort,
            },
        },
    )


@app.post("/subscriptions")
def create_subscription(
    session: Annotated[Session, Depends(get_session)],
    query: Annotated[str, Form()],
    chat_id: Annotated[str, Form()],
    area: Annotated[str, Form()] = "",
    min_salary: Annotated[str, Form()] = "",
) -> RedirectResponse:
    session.add(
        Subscription(
            query=query.strip(),
            area=area.strip() or settings.hh_area,
            chat_id=chat_id.strip(),
            min_salary=int(min_salary) if min_salary.strip().isdigit() else None,
            active=True,
        )
    )
    session.commit()
    return RedirectResponse(url="/", status_code=303)
