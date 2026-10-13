"""Background execution only for explicitly requested manual syncs."""
import json
from threading import Thread
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from database import SessionLocal
from models import CrmSyncJob
from crm_outbox_service import sync_tenant, channel_values

def job_result(job):
    return {"job_id":job.id,"status":job.status,"channel":job.channel,**json.loads(job.result_json),"error":job.error}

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
            result = sync_tenant(db,job.tenant_id,progress=report,channel=job.channel)
            job.status = "completed"
            job.result_json = json.dumps(result)
        except Exception as exc:
            db.rollback()
            job = db.get(CrmSyncJob,job_id)
            job.status = "failed"
            job.error = "Sync error: " + type(exc).__name__
        job.active_tenant = None
        db.commit()

def start_job(db, tenant_id, channel=None):
    if channel is not None:
        channel_values(channel)
    active_key = f"{tenant_id}:{channel}" if channel else tenant_id
    job = db.scalar(select(CrmSyncJob).where(CrmSyncJob.active_tenant == active_key))
    if job:
        return job_result(job)
    job = CrmSyncJob(tenant_id=tenant_id,active_tenant=active_key,channel=channel)
    db.add(job)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        job = db.scalar(select(CrmSyncJob).where(CrmSyncJob.active_tenant == active_key))
        if not job:
            raise
        return job_result(job)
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
