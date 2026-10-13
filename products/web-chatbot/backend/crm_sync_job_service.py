"""Background execution only for explicitly requested manual syncs."""
import json
from threading import Thread
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from database import SessionLocal
from models import CrmSyncJob
from crm_outbox_service import sync_tenant, channel_values, normalize_tiers, SYNC_TIERS

def job_result(job):
    return {"job_id":job.id,"status":job.status,"channel":job.channel,"tiers":json.loads(job.tiers_json) if job.tiers_json else None,**json.loads(job.result_json),"error":job.error}

def run_job(job_id):
    with SessionLocal() as db:
        job = db.get(CrmSyncJob,job_id)
        if not job or job.status != "queued":
            return
        job.status = "running"
        db.commit()
        try:
            def report(result):
                job.result_json = json.dumps(result)
                db.commit()
            result = sync_tenant(db,job.tenant_id,progress=report,channel=job.channel,tiers=json.loads(job.tiers_json) if job.tiers_json else None)
            job.status = "completed"
            job.result_json = json.dumps(result)
        except Exception as exc:
            db.rollback()
            job = db.get(CrmSyncJob,job_id)
            job.status = "failed"
            job.error = "Sync error: " + type(exc).__name__
        job.active_tenant = None
        db.commit()

class ActiveSelectionConflict(ValueError):
    pass


def _reuse_job(job, tiers):
    existing = json.loads(job.tiers_json) if job.tiers_json else list(SYNC_TIERS)
    if existing != (tiers if tiers is not None else list(SYNC_TIERS)):
        raise ActiveSelectionConflict("This channel is syncing a different selection. Wait for it to finish, then try again.")
    return job_result(job)


def start_job(db, tenant_id, channel=None, tiers=None):
    tiers = normalize_tiers(tiers)
    if channel is not None:
        channel_values(channel)
    active_key = f"{tenant_id}:{channel}" if channel else tenant_id
    job = db.scalar(select(CrmSyncJob).where(CrmSyncJob.active_tenant == active_key))
    if job:
        return _reuse_job(job, tiers)
    job = CrmSyncJob(tenant_id=tenant_id,active_tenant=active_key,channel=channel,tiers_json=json.dumps(tiers) if tiers is not None else None)
    db.add(job)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        job = db.scalar(select(CrmSyncJob).where(CrmSyncJob.active_tenant == active_key))
        if not job:
            raise
        return _reuse_job(job, tiers)
    result = job_result(job)
    Thread(target=run_job,args=(job.id,),daemon=True).start()
    return result

def recover_jobs():
    # A restart leaves claimed outbox rows safe. Make interrupted jobs visible;
    # another manual click can resume the remaining queue after lease expiry.
    with SessionLocal() as db:
        jobs = db.scalars(select(CrmSyncJob).where(CrmSyncJob.active_tenant.is_not(None))).all()
        for job in jobs:
            job.status = "failed"
            job.error = "Sync interrupted by server restart; click the same channel sync button to resume."
            job.active_tenant = None
        db.commit()
