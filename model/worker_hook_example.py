"""Minimal APScheduler hook for Backend teammate to trigger Pharmora AI/ML jobs.

Usage:
    python worker_hook_example.py          # starts blocking scheduler
    python worker_hook_example.py --once   # runs one dry-run cycle and exits
"""

from __future__ import annotations

import logging
import sys
from pathlib import Path

from apscheduler.schedulers.blocking import BlockingScheduler

ROOT_DIR = Path(__file__).resolve().parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from ml.pipeline import run_pipeline

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
log = logging.getLogger("pharmora.worker")


def job_hourly_refresh() -> None:
    """Hourly lightweight inference refresh (no retraining) for alerts & reorders."""
    log.info("Running hourly inference refresh (retrain=False)...")
    summary = run_pipeline(retrain=False)
    log.info(
        "Hourly complete: shortage_open=%s, expiry_open=%s, reorders=%s",
        summary["shortage_alerts_open"],
        summary["expiry_alerts_open"],
        summary["reorder_nonzero"],
    )


def job_nightly_pipeline() -> None:
    """Nightly full inference pass updating outputs/tables for DB sync."""
    log.info("Running nightly Pharmora pipeline (retrain=False)...")
    summary = run_pipeline(retrain=False)
    log.info("Nightly complete: forecast_rows=%s, fallback_rows=%s", summary["forecast_rows"], summary["fallback_rows"])


def job_weekly_retrain() -> None:
    """Weekly global XGBoost quantile model retraining."""
    log.info("Running weekly M1 XGBoost retraining (retrain=True)...")
    summary = run_pipeline(retrain=True)
    log.info("Weekly retrain complete: model_version=%s", summary["model_version"])


def main() -> None:
    if "--once" in sys.argv:
        job_hourly_refresh()
        return

    scheduler = BlockingScheduler(timezone="Asia/Kolkata")
    scheduler.add_job(job_hourly_refresh, "interval", hours=1, id="pharmora_hourly")
    scheduler.add_job(job_nightly_pipeline, "cron", hour=2, minute=0, id="pharmora_nightly")
    scheduler.add_job(job_weekly_retrain, "cron", day_of_week="sun", hour=3, minute=0, id="pharmora_weekly_retrain")

    log.info("Pharmora APScheduler worker started (hourly, nightly 02:00 IST, weekly Sun 03:00 IST).")
    scheduler.start()


if __name__ == "__main__":
    main()
