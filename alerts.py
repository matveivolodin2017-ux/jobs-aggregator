"""Telegram notifications via the Bot API (sendMessage)."""
import html
import logging

import httpx

from config import settings
from models import Subscription, Vacancy

logger = logging.getLogger(__name__)

TELEGRAM_API_URL = "https://api.telegram.org/bot{token}/sendMessage"


def send_telegram(chat_id: str, text: str) -> bool:
    """Send a single HTML message. Returns True on success."""
    if not settings.telegram_bot_token:
        logger.warning("TELEGRAM_BOT_TOKEN is not set; skipping notification")
        return False

    url = TELEGRAM_API_URL.format(token=settings.telegram_bot_token)
    payload = {
        "chat_id": chat_id,
        "text": text,
        "parse_mode": "HTML",
        "disable_web_page_preview": True,
    }
    try:
        with httpx.Client(timeout=15.0) as client:
            response = client.post(url, json=payload)
            response.raise_for_status()
        return True
    except httpx.HTTPError as exc:
        logger.error("Failed to send Telegram message: %s", exc)
        return False


def _format_salary(vacancy: Vacancy) -> str:
    currency = vacancy.currency or ""
    if vacancy.salary_from and vacancy.salary_to:
        return f"{vacancy.salary_from}-{vacancy.salary_to} {currency}".strip()
    if vacancy.salary_from:
        return f"from {vacancy.salary_from} {currency}".strip()
    if vacancy.salary_to:
        return f"up to {vacancy.salary_to} {currency}".strip()
    return "salary not specified"


def _format_vacancy(vacancy: Vacancy) -> str:
    title = html.escape(vacancy.title)
    employer = html.escape(vacancy.employer)
    url = html.escape(vacancy.url)
    return f'- <a href="{url}">{title}</a> - {employer} ({_format_salary(vacancy)})'


def notify_new(subscription: Subscription, new_vacancies: list[Vacancy]) -> None:
    """Notify the subscription owner about newly found vacancies."""
    if not new_vacancies:
        return
    query = html.escape(subscription.query)
    header = f"<b>{len(new_vacancies)} new vacancies</b> for \"{query}\""
    lines = [header, *[_format_vacancy(v) for v in new_vacancies]]
    send_telegram(subscription.chat_id, "\n".join(lines))
