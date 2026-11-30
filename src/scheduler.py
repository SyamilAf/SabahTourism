"""
Automatic (scheduled) updates using APScheduler.

* Inside the dashboard: `start_background_scheduler()` starts one background
  scheduler per Streamlit server process.
* Standalone: `python -m src.scheduler` runs a blocking scheduler, e.g. as a
  service / Windows Task Scheduler entry, independent of the dashboard.
"""
from __future__ import annotations

import logging

from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.schedulers.blocking import BlockingScheduler
from apscheduler.triggers.cron import CronTrigger

import config
from src import pipeline

JOB_ID = "monthly_tourism_update"
log = logging.getLogger(__name__)


def scheduled_job() -> None:
    results = pipeline.run_all(trigger="scheduled")
    for r in results:
        log.info("Scheduled update %s -> %s (%s)", r["source"], r["status"], r["message"][:200])


def _trigger() -> CronTrigger:
    return CronTrigger(timezone=config.SCHEDULER_TIMEZONE, **config.SCHEDULE)


def start_background_scheduler() -> BackgroundScheduler:
    sched = BackgroundScheduler(timezone=config.SCHEDULER_TIMEZONE)
    sched.add_job(scheduled_job, _trigger(), id=JOB_ID, replace_existing=True,
                  coalesce=True, misfire_grace_time=24 * 3600)
    sched.start()
    return sched


def next_scheduled_run() -> str:
    """Next automatic run according to config.SCHEDULE (no scheduler object needed)."""
    from datetime import datetime
    from zoneinfo import ZoneInfo
    t = _trigger().get_next_fire_time(None, datetime.now(ZoneInfo(config.SCHEDULER_TIMEZONE)))
    return t.strftime("%d %b %Y, %H:%M %Z") if t else "not scheduled"


def next_run_time(sched) -> str:
    job = sched.get_job(JOB_ID) if sched else None
    return job.next_run_time.strftime("%d %b %Y, %H:%M %Z") if job and job.next_run_time else "not scheduled"


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    sched = BlockingScheduler(timezone=config.SCHEDULER_TIMEZONE)
    sched.add_job(scheduled_job, _trigger(), id=JOB_ID)
    log.info("Scheduler started: %s", config.SCHEDULE)
    sched.start()
