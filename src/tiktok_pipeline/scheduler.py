"""APScheduler driver for cron-style posting."""

from __future__ import annotations

from pathlib import Path

from apscheduler.schedulers.blocking import BlockingScheduler
from apscheduler.triggers.cron import CronTrigger

from tiktok_pipeline.config import AppConfig
from tiktok_pipeline.pipeline import make_one, upload_one


def run_scheduler(cfg: AppConfig, repo_root: Path) -> None:
    scheduler = BlockingScheduler(timezone="UTC")

    def job() -> None:
        result = make_one(cfg, repo_root)
        if result is None:
            return
        if cfg.upload.enabled:
            upload_one(cfg, repo_root, result)

    for hhmm in cfg.upload.schedule.times_of_day_utc:
        hh, mm = hhmm.split(":")
        scheduler.add_job(
            job,
            CronTrigger(hour=int(hh), minute=int(mm)),
            id=f"post-{hhmm}",
            misfire_grace_time=300,
        )
    print(f"[scheduler] {len(cfg.upload.schedule.times_of_day_utc)} cron jobs registered (UTC).")
    print("[scheduler] press Ctrl+C to stop.")
    scheduler.start()
