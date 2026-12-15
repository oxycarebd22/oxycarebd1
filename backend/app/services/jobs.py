"""Scheduler + jobs (Wave 3.3): in-process asyncio loop, DB lock table so
multiple workers do not double-run, `job_runs` records every run. Jobs are
idempotent (safe to run twice) and directly callable in tests."""
import asyncio
import json
import logging
import uuid
from datetime import datetime, timedelta, timezone

logger = logging.getLogger("oxycarebd.jobs")


def aware(dt):
    if dt is None:
        return None
    return dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt


def now():
    return datetime.now(timezone.utc)


# ---------------- individual jobs (fn(db, settings, application) -> counts) ----------------

def job_expire_subscriptions(db, settings=None, application=None):
    from ..models import Plan, Subscription, User
    from .notify import log_activity, notify

    free = db.query(Plan).filter(Plan.name == "Free").first()
    expired = 0
    subs = db.query(Subscription).filter(Subscription.status == "active").all()
    for sub in subs:
        end = aware(sub.current_period_end)
        if end is None or end >= now():
            continue
        sub.status = "expired"
        user = db.get(User, sub.user_id)
        if user is not None and free is not None:
            user.plan_id = free.id
        notify(db, sub.user_id, "plan_expired", {"subscription_id": sub.id},
               dedupe_key=f"plan_expired:{sub.id}:{end.date().isoformat()}", outbox=_outbox(application))
        log_activity(db, sub.user_id, "plan_expired", {"subscription_id": sub.id})
        expired += 1
    return {"expired": expired}


def _outbox(application):
    return getattr(application.state, "dev_outbox", None) if application is not None else None


def job_expiry_warnings(db, settings=None, application=None):
    from ..models import Subscription
    from .notify import notify

    sent = 0
    today = now().date()
    for sub in db.query(Subscription).filter(Subscription.status == "active").all():
        end = aware(sub.current_period_end)
        if end is None:
            continue
        days = (end.date() - today).days
        if days not in (7, 1):
            continue
        n = notify(db, sub.user_id, "plan_expiring",
                   {"subscription_id": sub.id, "days_left": days, "ends_at": end.isoformat()},
                   dedupe_key=f"expiry:{sub.id}:{days}:{end.date().isoformat()}",
                   outbox=_outbox(application))
        if n is not None:
            sent += 1
    return {"warned": sent}


def job_expire_payment_sessions(db, settings=None, application=None):
    from ..models import PaymentSession

    count = 0
    threshold = now() - timedelta(hours=24)
    for s in db.query(PaymentSession).filter(PaymentSession.status == "initiated").all():
        exp = aware(s.expires_at)
        created = aware(s.created_at)
        if (exp is not None and exp < now()) or (exp is None and created is not None and created < threshold):
            s.status = "expired"
            count += 1
    return {"expired_sessions": count}


def job_mark_webhook_processed(db, settings=None, application=None):
    from ..models import WebhookEvent, utcnow

    count = 0
    for ev in db.query(WebhookEvent).filter(WebhookEvent.processed.is_(True),
                                            WebhookEvent.processed_at.is_(None)).all():
        ev.processed_at = utcnow()
        count += 1
    return {"marked": count}


def job_purge_visitor_hashes(db, settings=None, application=None):
    from ..models import VisitorHash

    cutoff = now().date() - timedelta(days=2)
    deleted = db.query(VisitorHash).filter(VisitorHash.day < cutoff).delete()
    return {"purged_hashes": int(deleted or 0)}


def job_purge_trash(db, settings=None, application=None):
    import shutil
    from pathlib import Path

    from .. import config
    from ..models import Site, SiteVersion

    cutoff = now() - timedelta(days=30)
    purged = 0
    rows = db.query(Site).filter(Site.deleted_at.isnot(None)).all()
    stale = [s for s in rows if aware(s.deleted_at) is not None and aware(s.deleted_at) < cutoff]
    for s in stale:
        db.query(SiteVersion).filter(SiteVersion.site_id == s.id).delete()
        db.delete(s)
        purged += 1
    if stale:
        # One scan of the trash dir instead of a glob per site.
        subdomains = tuple(s.subdomain for s in stale)
        trash = Path(config.PUBLISH_DIR) / "_trash"
        if trash.is_dir():
            for d in trash.iterdir():
                if d.is_dir() and d.name.startswith(subdomains):
                    shutil.rmtree(d, ignore_errors=True)
    return {"purged_sites": purged}


def job_flush_analytics(db, settings=None, application=None):
    if application is None:
        return {"flushed": 0}
    buf = getattr(application.state, "analytics_buffer", None)
    factory = getattr(application.state, "session_factory", None)
    if buf is None or factory is None:
        return {"flushed": 0}
    return {"flushed": buf.flush(factory)}


JOBS = {
    "expire_subscriptions": job_expire_subscriptions,
    "expiry_warnings": job_expiry_warnings,
    "expire_payment_sessions": job_expire_payment_sessions,
    "mark_webhook_processed": job_mark_webhook_processed,
    "purge_visitor_hashes": job_purge_visitor_hashes,
    "purge_trash": job_purge_trash,
    "flush_analytics": job_flush_analytics,
}


def _acquire_lock(db, name: str, owner: str, minutes: int = 10) -> bool:
    from ..models import JobLock

    row = db.query(JobLock).filter(JobLock.name == name).first()
    t = now()
    if row is None:
        db.add(JobLock(name=name, locked_by=owner, locked_until=t + timedelta(minutes=minutes), updated_at=t))
        db.commit()
        return True
    until = aware(row.locked_until)
    if until is None or until < t:
        row.locked_by = owner
        row.locked_until = t + timedelta(minutes=minutes)
        row.updated_at = t
        db.commit()
        return True
    return False


def _release_lock(db, name: str, owner: str) -> None:
    from ..models import JobLock

    row = db.query(JobLock).filter(JobLock.name == name, JobLock.locked_by == owner).first()
    if row is not None:
        row.locked_until = now()
        row.updated_at = now()


def run_job(name: str, session_factory, settings=None, application=None) -> dict:
    """Run one job under the DB lock; record a job_runs row. Returns counts."""
    from ..models import JobRun, utcnow

    fn = JOBS[name]
    owner = f"{name}:{uuid.uuid4().hex[:8]}"
    db = session_factory()
    run = JobRun(job_name=name, started_at=utcnow(), status="running")
    db.add(run)
    db.commit()
    try:
        if not _acquire_lock(db, name, owner):
            run.status = "skipped_locked"
            run.finished_at = utcnow()
            db.commit()
            return {"skipped": 1}
        counts = fn(db, settings=settings, application=application) or {}
        run.counts = json.dumps(counts)
        run.status = "ok"
        run.finished_at = utcnow()
        _release_lock(db, name, owner)
        db.commit()
        return counts
    except Exception as exc:  # noqa: BLE001 — recorded, not swallowed silently
        db.rollback()
        # Release the lock: _acquire_lock already committed it, so without
        # this the job stays skipped_locked until locked_until (10 min).
        _release_lock(db, name, owner)
        run.status = "failed"
        run.error = str(exc)[:1000]
        run.finished_at = utcnow()
        db.commit()
        logger.exception("job %s failed", name)
        raise
    finally:
        db.close()


# Per-job cadence (seconds). Previously every job ran every 60s: full-table
# scans, trash rmtree globs and job_runs/lock writes every minute even when
# idle (DB pressure), and one failing job aborted the rest of the cycle.
JOB_INTERVALS = {
    "flush_analytics": 30,
    "expire_payment_sessions": 300,
    "mark_webhook_processed": 300,
    "expire_subscriptions": 3600,
    "expiry_warnings": 3600,
    "purge_visitor_hashes": 86400,
    "purge_trash": 86400,
}
SCHEDULER_TICK_SECONDS = 15


def _due_jobs(last_runs: dict, monotonic_now: float) -> list:
    """Jobs whose interval elapsed since last attempt (missing = due now)."""
    return [name for name, interval in JOB_INTERVALS.items()
            if monotonic_now - last_runs.get(name, float("-inf")) >= interval]


async def scheduler_loop(application) -> None:
    """Tick every SCHEDULER_TICK_SECONDS; run each job on its own cadence.

    A failing job is isolated (logged, others still run) and its next
    attempt is deferred to its next cadence slot instead of retrying
    every tick, so a broken job cannot hammer the DB.
    """
    settings = getattr(application.state, "settings", None)
    factory = getattr(application.state, "session_factory", None)
    last_runs: dict = {}
    while True:
        try:
            import time as _time

            for name in _due_jobs(last_runs, _time.monotonic()):
                # Mark before running: failed attempts also wait a full
                # interval (run_job records the failure in job_runs).
                last_runs[name] = _time.monotonic()
                try:
                    await asyncio.to_thread(run_job, name, factory, settings, application)
                except asyncio.CancelledError:
                    raise
                except Exception:
                    logger.exception("scheduler job %s failed", name)
        except asyncio.CancelledError:
            raise
        except Exception:
            logger.exception("scheduler iteration failed")
        await asyncio.sleep(SCHEDULER_TICK_SECONDS)


def start_scheduler(application):
    return asyncio.create_task(scheduler_loop(application))
