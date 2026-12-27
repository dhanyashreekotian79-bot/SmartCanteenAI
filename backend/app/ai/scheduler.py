"""Singleton APScheduler background agent for SmartCanteen AI.

Runs safely inside FastAPI's lifespan with:
  - Module-level lock + singleton flag (never starts duplicate scheduler instances)
  - Idempotent execution keyed by (job_name, window_key) in scheduled_job_runs
  - Clean startup & shutdown lifecycle
"""

from datetime import datetime, timezone
import threading
from typing import Any, Callable, Dict, List, Optional

from apscheduler.schedulers.background import BackgroundScheduler
from sqlalchemy.orm import Session

from app.ai.agent_orchestrator import SmartCanteenOrchestrator
from app.core.database import SessionLocal
from app.core.logging import get_logger
from app.core.security import utc_now
from app.models.agent import ScheduledJobRun

logger = get_logger(__name__)

_scheduler_lock = threading.Lock()
_scheduler_instance: Optional[BackgroundScheduler] = None


def _bucket_window(minutes: int) -> str:
    now = datetime.now(timezone.utc)
    if minutes >= 1440:
        return now.strftime("%Y-%m-%d")
    bucket_min = (now.minute // minutes) * minutes
    return now.strftime(f"%Y-%m-%dT%H:{bucket_min:02d}")


JOB_DEFINITIONS: Dict[str, Dict[str, Any]] = {
    "morning_demand_analysis": {
        "task_type": "DEMAND",
        "cadence": "Daily at 06:00 UTC",
        "window_minutes": 1440,
        "description": "Analyse historical orders and generate demand forecasts & confidence metrics.",
    },
    "inventory_monitoring": {
        "task_type": "INVENTORY",
        "cadence": "Every 30 minutes",
        "window_minutes": 30,
        "description": "Detect low-stock/expiring ingredients and stage restock approval requests.",
    },
    "order_monitoring": {
        "task_type": "ORDERS",
        "cadence": "Every 10 minutes",
        "window_minutes": 10,
        "description": "Identify unusually delayed active orders and alert administrators.",
    },
    "waste_analysis": {
        "task_type": "WASTAGE",
        "cadence": "Daily at 20:30 UTC",
        "window_minutes": 1440,
        "description": "Generate daily food wastage insights and batch reduction suggestions.",
    },
    "daily_operational_summary": {
        "task_type": "SUMMARY",
        "cadence": "Daily at 21:00 UTC",
        "window_minutes": 1440,
        "description": "Summarize sales, queue, inventory health, and wastage.",
    },
    "prediction_evaluation": {
        "task_type": "EVALUATE",
        "cadence": "Daily at 21:15 UTC",
        "window_minutes": 1440,
        "description": "Compare past forecasts against actual order totals for MAE/RMSE tracking.",
    },
}


def execute_scheduled_job(
    job_name: str,
    *,
    db: Optional[Session] = None,
    force: bool = False,
    window_key_override: Optional[str] = None,
) -> Dict[str, Any]:
    """Execute one registered background job idempotently."""
    if job_name not in JOB_DEFINITIONS:
        raise ValueError(f"Unknown scheduler job: {job_name}")

    meta = JOB_DEFINITIONS[job_name]
    window_key = window_key_override or _bucket_window(meta["window_minutes"])
    owns_session = db is None
    session = db or SessionLocal()

    try:
        existing = (
            session.query(ScheduledJobRun)
            .filter(ScheduledJobRun.job_name == job_name, ScheduledJobRun.window_key == window_key)
            .first()
        )
        if existing is not None and not force:
            return {
                "job_name": job_name,
                "window_key": window_key,
                "status": "SKIPPED",
                "summary": f"Already executed for window {window_key}.",
            }

        if existing is None:
            record = ScheduledJobRun(
                job_name=job_name,
                window_key=window_key,
                status="RUNNING",
            )
            session.add(record)
            session.commit()
        else:
            record = existing
            record.status = "RUNNING"
            record.started_at = utc_now()
            session.commit()

        orch = SmartCanteenOrchestrator(session)
        res = orch.run_task(
            task_type=meta["task_type"],
            trigger_source="SCHEDULED",
            window_key=window_key,
        )

        record.agent_log_id = res["run_id"]
        record.status = "SUCCESS" if res["status"] == "COMPLETED" else "FAILED"
        record.summary = res["summary"]
        record.completed_at = utc_now()
        session.commit()

        return {
            "job_name": job_name,
            "window_key": window_key,
            "status": record.status,
            "agent_log_id": res["run_id"],
            "summary": res["summary"],
        }
    except Exception as exc:
        session.rollback()
        logger.exception("Scheduled job %s failed: %s", job_name, exc)
        return {"job_name": job_name, "window_key": window_key, "status": "FAILED", "summary": str(exc)}
    finally:
        if owns_session:
            session.close()


def _job_runner(job_name: str) -> Callable[[], None]:
    def _run() -> None:
        execute_scheduled_job(job_name)
    return _run


def start_scheduler() -> bool:
    """Start the singleton background scheduler exactly once. Returns True if newly started."""
    global _scheduler_instance
    with _scheduler_lock:
        if _scheduler_instance is not None and _scheduler_instance.running:
            logger.info("Singleton scheduler already running; skipping duplicate start.")
            return False

        sched = BackgroundScheduler(timezone="UTC")
        sched.add_job(_job_runner("morning_demand_analysis"), "cron", hour=6, minute=0, id="morning_demand_analysis", replace_existing=True)
        sched.add_job(_job_runner("inventory_monitoring"), "interval", minutes=30, id="inventory_monitoring", replace_existing=True)
        sched.add_job(_job_runner("order_monitoring"), "interval", minutes=10, id="order_monitoring", replace_existing=True)
        sched.add_job(_job_runner("waste_analysis"), "cron", hour=20, minute=30, id="waste_analysis", replace_existing=True)
        sched.add_job(_job_runner("daily_operational_summary"), "cron", hour=21, minute=0, id="daily_operational_summary", replace_existing=True)
        sched.add_job(_job_runner("prediction_evaluation"), "cron", hour=21, minute=15, id="prediction_evaluation", replace_existing=True)
        sched.start()
        _scheduler_instance = sched
        logger.info("Started SmartCanteen singleton background scheduler with 6 jobs.")
        return True


def stop_scheduler() -> None:
    """Cleanly stop the singleton background scheduler if running."""
    global _scheduler_instance
    with _scheduler_lock:
        if _scheduler_instance is not None:
            if _scheduler_instance.running:
                _scheduler_instance.shutdown(wait=False)
            _scheduler_instance = None
            logger.info("Stopped SmartCanteen singleton background scheduler.")


def get_scheduler_status(db: Session) -> Dict[str, Any]:
    """Return live running status, configured jobs, and recent execution history."""
    running = bool(_scheduler_instance is not None and _scheduler_instance.running)
    next_runs: dict[str, Optional[str]] = {}
    if running and _scheduler_instance is not None:
        for job in _scheduler_instance.get_jobs():
            next_runs[job.id] = job.next_run_time.isoformat() if job.next_run_time else None

    recent = db.query(ScheduledJobRun).order_by(ScheduledJobRun.started_at.desc()).limit(25).all()
    jobs_out: List[Dict[str, Any]] = []
    for name, meta in JOB_DEFINITIONS.items():
        last = next((r for r in recent if r.job_name == name), None)
        jobs_out.append(
            {
                "job_name": name,
                "task_type": meta["task_type"],
                "cadence": meta["cadence"],
                "description": meta["description"],
                "next_run_at": next_runs.get(name),
                "last_status": last.status if last else "NEVER_RUN",
                "last_window_key": last.window_key if last else None,
                "last_summary": last.summary if last else None,
            }
        )

    return {
        "running": running,
        "jobs": jobs_out,
        "recent_runs": [
            {
                "id": r.id,
                "job_name": r.job_name,
                "window_key": r.window_key,
                "status": r.status,
                "summary": r.summary,
                "started_at": r.started_at.isoformat(),
            }
            for r in recent
        ],
    }
