"""APScheduler 调度服务：按维度的 cron 表达式定期采集 + 趋势聚合。"""
from __future__ import annotations

from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger

from app.collectors.registry import COLLECTORS, get_collector
from app.core.config import settings
from app.core.database import session_scope
from app.services.aggregation import aggregate_snapshots
from app.utils.logging import logger

_scheduler: BackgroundScheduler | None = None


def _run_dimension(dimension: str) -> None:
    try:
        logger.info(f"[scheduler] start: {dimension}")
        get_collector(dimension).run(trigger="schedule")
    except Exception as e:  # noqa: BLE001
        logger.exception(f"[scheduler] failed: {dimension} -> {e}")


def _run_aggregation() -> None:
    try:
        with session_scope() as s:
            aggregate_snapshots(s, period_type="month")
            aggregate_snapshots(s, period_type="week")
    except Exception as e:  # noqa: BLE001
        logger.exception(f"[scheduler] aggregation failed: {e}")


_DIMENSION_CRONS: dict[str, str] = {
    "national_funding": settings.SCHED_NATIONAL_FUNDING,
    "pilot": settings.SCHED_PILOT,
    "local_funding": settings.SCHED_LOCAL_FUNDING,
    "pe_financing": settings.SCHED_PE_FINANCING,
    "policy_tracking": settings.SCHED_POLICY_TRACK,
}


def start_scheduler() -> BackgroundScheduler:
    global _scheduler
    if _scheduler is not None:
        return _scheduler
    sched = BackgroundScheduler(timezone="Asia/Shanghai")
    for dim, cron in _DIMENSION_CRONS.items():
        if dim not in COLLECTORS:
            continue
        try:
            trigger = CronTrigger.from_crontab(cron, timezone="Asia/Shanghai")
        except Exception as e:  # noqa: BLE001
            logger.error(f"[scheduler] invalid cron for {dim}: {cron} -> {e}")
            continue
        sched.add_job(
            _run_dimension,
            trigger=trigger,
            args=[dim],
            id=f"collect_{dim}",
            replace_existing=True,
            misfire_grace_time=3600,
        )
        logger.info(f"[scheduler] register {dim}: {cron}")
    # 每天凌晨 1 点重算趋势
    sched.add_job(
        _run_aggregation,
        trigger=CronTrigger.from_crontab("0 1 * * *", timezone="Asia/Shanghai"),
        id="aggregate_trends",
        replace_existing=True,
    )
    sched.start()
    _scheduler = sched
    logger.info("[scheduler] started")
    return sched


def stop_scheduler() -> None:
    global _scheduler
    if _scheduler is not None:
        _scheduler.shutdown(wait=False)
        _scheduler = None
        logger.info("[scheduler] stopped")


def get_scheduler() -> BackgroundScheduler | None:
    return _scheduler
