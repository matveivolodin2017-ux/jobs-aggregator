"""Background scheduler: periodically collect vacancies and send alerts."""
import logging
import time

from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.interval import IntervalTrigger

from alerts import notify_new
from collector import collect_subscriptions
from config import settings
from db import SessionLocal, init_db

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s %(message)s",
)
logger = logging.getLogger(__name__)


def poll_once() -> None:
    """Single polling cycle: collect for all subscriptions and dispatch alerts."""
    with SessionLocal() as session:
        results = collect_subscriptions(session)
        total_new = sum(len(new) for _, new in results)
        for subscription, new_vacancies in results:
            notify_new(subscription, new_vacancies)
    logger.info(
        "Polling finished: %d subscriptions, %d new vacancies",
        len(results),
        total_new,
    )


def build_scheduler() -> BackgroundScheduler:
    scheduler = BackgroundScheduler()
    scheduler.add_job(
        poll_once,
        trigger=IntervalTrigger(minutes=settings.poll_interval_minutes),
        id="poll_vacancies",
        replace_existing=True,
    )
    return scheduler


def main() -> None:
    init_db()
    logger.info(
        "Starting scheduler (interval=%d min)", settings.poll_interval_minutes
    )
    poll_once()  # run immediately, then repeat on the configured interval
    scheduler = build_scheduler()
    scheduler.start()
    try:
        while True:
            time.sleep(1)
    except (KeyboardInterrupt, SystemExit):
        logger.info("Shutting down scheduler")
        scheduler.shutdown()


if __name__ == "__main__":
    main()
