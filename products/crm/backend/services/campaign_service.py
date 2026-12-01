import hashlib
import json
import re
import time
from collections import Counter
from datetime import datetime, timedelta

from flask import current_app
from sqlalchemy import and_, or_

from extensions import db
from models import ActivityLog, Campaign, CampaignRecipient, CompanySettings, Lead, MessageEvent, MessageLog, Tenant, User
from routes.utils import current_tenant_id
from services.ai_followup_service import cancel_followups
from services.integration_service import configured_agency_id
from services.notification_service import notify_user_and_admins
from services.communication_email_service import send_communication_email_copy
from services import plan_service
from services.entitlement_service import EntitlementError, require_feature_access
from services.usage_meter_service import commit as commit_usage, reserve as reserve_usage
from services.whatsapp_service import provider_message_id, safe_provider_response, send_whatsapp_template, whatsapp_recipient


FINAL_RECIPIENT_STATUSES = {"read", "replied", "failed", "skipped", "opted_out", "cancelled"}
DELIVERY_RANK = {"queued": 0, "sending": 1, "accepted": 2, "sent": 3, "delivered": 4, "read": 5, "replied": 6}
OPT_OUT_WORDS = {"STOP", "UNSUBSCRIBE", "REMOVE", "CANCEL", "NO MORE", "STOP ALL"}
SAFE_LEAD_FIELDS = {
    "name", "phone", "email", "company", "service", "destination", "city", "deal_value",
    "travel_date", "tag", "status", "source", "branch", "assigned_name", "first_name", "last_name",
}


def normalize_phone(value):
    normalized = whatsapp_recipient(value)
    return normalized if 10 <= len(normalized) <= 15 and normalized.isdigit() else ""


def campaign_query(user):
    agency_id = configured_agency_id()
    # NULL covers campaigns created before agency-ready campaign storage existed.
    query = Campaign.query.filter(
        Campaign.tenant_id == current_tenant_id(),
        or_(Campaign.agency_id == agency_id, Campaign.agency_id.is_(None)),
    )
    return query if user.role == "admin" else query.filter(Campaign.created_by == user.id)


def scoped_leads(user, filters=None):
    filters = filters or {}
    query = Lead.query.filter(Lead.tenant_id == current_tenant_id())
    if user.role != "admin":
        query = query.filter(Lead.assigned_to == user.id)
    classification = str(filters.get("classification") or filters.get("audience_type") or "all").lower()
    if classification in {"hot", "warm", "cold"}:
        query = query.filter(Lead.tag == classification)
    if filters.get("status"):
        query = query.filter(Lead.status == str(filters["status"]).lower())
    if filters.get("source"):
        query = query.filter(Lead.source == str(filters["source"]).lower())
    if filters.get("service"):
        query = query.filter(Lead.service.ilike(f"%{str(filters['service']).strip()}%"))
    if filters.get("destination"):
        query = query.filter(Lead.destination.ilike(f"%{str(filters['destination']).strip()}%"))
    if filters.get("city"):
        query = query.filter(Lead.city.ilike(f"%{str(filters['city']).strip()}%"))
    if filters.get("assigned_to"):
        try:
            query = query.filter(Lead.assigned_to == int(filters["assigned_to"]))
        except (TypeError, ValueError):
            query = query.filter(Lead.id == -1)
    if filters.get("branch"):
        query = query.join(User, Lead.assigned_to == User.id).filter(User.branch == filters["branch"])
    if filters.get("created_from"):
        try:
            query = query.filter(Lead.created_at >= datetime.fromisoformat(str(filters["created_from"])[:10]))
        except ValueError:
            query = query.filter(Lead.id == -1)
    if filters.get("created_to"):
        try:
            query = query.filter(Lead.created_at < datetime.fromisoformat(str(filters["created_to"])[:10]) + timedelta(days=1))
        except ValueError:
            query = query.filter(Lead.id == -1)
    from services.lead_customization_service import apply_custom_filters, config_for_tenant
    query = apply_custom_filters(query, Lead, config_for_tenant(current_tenant_id()), "leads", filters)
    if str(filters.get("phone_availability") or "").lower() == "missing":
        query = query.filter(or_(Lead.phone.is_(None), Lead.phone == ""))
    elif str(filters.get("phone_availability") or "").lower() == "available":
        query = query.filter(Lead.phone.isnot(None), Lead.phone != "")
    if str(filters.get("opted_out") or "").lower() in {"1", "true", "yes"}:
        query = query.filter(Lead.opted_out.is_(True))
    elif str(filters.get("opted_out") or "").lower() in {"0", "false", "no"}:
        query = query.filter(or_(Lead.opted_out.is_(False), Lead.opted_out.is_(None)))
    consent = str(filters.get("marketing_consent") or "").lower()
    if consent == "granted":
        query = query.filter(or_(Lead.marketing_opt_in.is_(True), Lead.whatsapp_opt_in.is_(True)))
    elif consent == "pending":
        query = query.filter(Lead.marketing_opt_in.isnot(True), Lead.whatsapp_opt_in.isnot(True))
    return query.order_by(Lead.created_at.desc(), Lead.id.desc())


def lead_value(lead, field):
    if str(field).startswith("cf_"):
        from services.lead_customization_service import all_entity_fields, config_for_tenant, custom_values, display_custom_value
        definition = next((item for item in all_entity_fields(config_for_tenant(lead.tenant_id)) if item["key"] == field), None)
        return display_custom_value(definition, custom_values(lead).get(field)) if definition else ""
    if field == "first_name":
        return (lead.name or "").split()[0] if lead.name else ""
    if field == "last_name":
        parts = (lead.name or "").split(maxsplit=1)
        return parts[1] if len(parts) > 1 else ""
    if field == "assigned_name":
        return lead.assigned_user.name if lead.assigned_user else ""
    if field == "branch":
        return lead.assigned_user.branch if lead.assigned_user else ""
    if field not in SAFE_LEAD_FIELDS:
        return ""
    value = getattr(lead, field, "")
    return value.isoformat() if hasattr(value, "isoformat") else str(value or "")


def required_body_variables(template_snapshot):
    components = (template_snapshot or {}).get("components") or []
    body = next((component.get("text", "") for component in components if component.get("type") == "BODY"), "")
    return sorted({int(value) for value in re.findall(r"\{\{(\d+)\}\}", body)})


def render_template_variables(lead, mapping, template_snapshot):
    mapping = mapping or {}
    body_mapping = mapping.get("body") if isinstance(mapping.get("body"), dict) else mapping
    rendered = {}
    missing = []
    for index in required_body_variables(template_snapshot):
        config = body_mapping.get(str(index), {}) if isinstance(body_mapping, dict) else {}
        if isinstance(config, str):
            config = {"field": config}
        field = str(config.get("field") or "")
        if field == "fixed":
            value = str(config.get("value") or "").strip()
        else:
            value = lead_value(lead, field)
        if not value and config.get("fallback") not in (None, ""):
            value = str(config["fallback"]).strip()
        if not value:
            missing.append(index)
        rendered[str(index)] = value[:1024]
    return rendered, missing


def audience_analysis(user, filters=None, mapping=None, template_snapshot=None, preview_limit=50):
    rows = scoped_leads(user, filters).all()
    require_consent = current_app.config.get("CAMPAIGN_REQUIRE_MARKETING_CONSENT", True)
    seen = set()
    opted_out_phones = {normalize_phone(lead.phone) for lead in rows if lead.opted_out and normalize_phone(lead.phone)}
    eligible = []
    excluded = []
    reasons = Counter()
    for lead in rows:
        phone = normalize_phone(lead.phone)
        reason = None
        rendered, missing = render_template_variables(lead, mapping, template_snapshot or {})
        if not phone:
            reason = "invalid_or_missing_phone"
        elif lead.opted_out or phone in opted_out_phones:
            reason = "opted_out"
        elif require_consent and not (lead.marketing_opt_in or lead.whatsapp_opt_in):
            reason = "consent_required"
        elif phone in seen:
            reason = "duplicate_phone"
        elif missing:
            reason = "missing_template_variable"
        if phone:
            seen.add(phone)
        if reason:
            reasons[reason] += 1
            excluded.append({"lead": lead, "phone": phone or str(lead.phone or ""), "reason": reason, "rendered": rendered})
        else:
            eligible.append({"lead": lead, "phone": phone, "rendered": rendered})
    def public(item):
        lead = item["lead"]
        from services.lead_customization_service import all_entity_fields, config_for_tenant, is_custom_key
        configured_values = {field["key"]: lead_value(lead, field["key"]) for field in all_entity_fields(config_for_tenant(lead.tenant_id)) if is_custom_key(field["key"]) and field.get("show_detail", True)}
        return {
            **configured_values,
            "id": lead.id, "name": lead.name, "phone": lead.phone, "normalized_phone": item["phone"],
            "email": lead.email, "company": lead.company, "classification": lead.tag, "status": lead.status,
            "source": lead.source, "service": lead.service, "destination": lead.destination, "city": lead.city,
            "assigned_name": lead.assigned_user.name if lead.assigned_user else None,
            "branch": lead.assigned_user.branch if lead.assigned_user else None,
            "marketing_opt_in": bool(lead.marketing_opt_in or lead.whatsapp_opt_in), "opted_out": bool(lead.opted_out),
            "created_at": lead.created_at.isoformat() if lead.created_at else None,
            "reason": item.get("reason"), "rendered_variables": item.get("rendered") or {},
        }
    return {
        "total_count": len(rows), "eligible_count": len(eligible), "excluded_count": len(excluded),
        "exclusion_reasons": dict(reasons),
        "eligible": eligible, "excluded": excluded,
        "preview": [public(item) for item in (eligible + excluded)[:preview_limit]],
    }


# Analytics groups. Each one answers "who" for a dashboard tile and its CSV.
# Definitions match refresh_campaign_counts so a tile and its download agree.
RECIPIENT_GROUPS = (
    "all", "sent", "delivered", "read", "replied", "not_delivered", "failed", "not_sent", "pending",
)
NOT_SENT_STATUSES = ("skipped", "opted_out", "cancelled")
PENDING_STATUSES = ("queued", "sending", "retry", "accepted")


def actual_recipient_filter():
    """Exclude single test sends from campaign analytics."""
    return or_(CampaignRecipient.skip_reason.is_(None), CampaignRecipient.skip_reason != "test_recipient")


def apply_recipient_group(query, group):
    group = str(group or "all").lower()
    if group == "sent":
        return query.filter(CampaignRecipient.sent_at.isnot(None))
    if group == "delivered":
        return query.filter(CampaignRecipient.delivered_at.isnot(None))
    if group == "read":
        return query.filter(or_(CampaignRecipient.read_at.isnot(None), CampaignRecipient.reply_count > 0))
    if group == "replied":
        return query.filter(CampaignRecipient.reply_count > 0)
    if group == "not_delivered":
        return query.filter(
            CampaignRecipient.sent_at.isnot(None), CampaignRecipient.delivered_at.is_(None),
            CampaignRecipient.read_at.is_(None), CampaignRecipient.reply_count == 0,
            CampaignRecipient.status != "failed",
        )
    if group == "failed":
        return query.filter(CampaignRecipient.status == "failed")
    if group == "not_sent":
        # A lead who received the message and then replied STOP is opted_out
        # too; only rows that never left the CRM count as "not sent".
        return query.filter(CampaignRecipient.status.in_(NOT_SENT_STATUSES), CampaignRecipient.sent_at.is_(None))
    if group == "pending":
        return query.filter(CampaignRecipient.status.in_(PENDING_STATUSES), CampaignRecipient.sent_at.is_(None))
    return query


def campaign_breakdown(campaign):
    base = CampaignRecipient.query.filter_by(tenant_id=campaign.tenant_id, campaign_id=campaign.id).filter(actual_recipient_filter())
    groups = {group: apply_recipient_group(base, group).count() for group in RECIPIENT_GROUPS}

    def reasons(column, statuses, limit=8, unsent_only=False):
        query = (db.session.query(column, db.func.count(CampaignRecipient.id))
                 .filter(CampaignRecipient.tenant_id == campaign.tenant_id, CampaignRecipient.campaign_id == campaign.id)
                 .filter(actual_recipient_filter(), CampaignRecipient.status.in_(statuses)))
        if unsent_only:
            query = query.filter(CampaignRecipient.sent_at.is_(None))
        rows = (query
                .group_by(column).order_by(db.func.count(CampaignRecipient.id).desc()).limit(limit).all())
        return [{"reason": reason or "unknown", "count": count} for reason, count in rows]

    sent = groups["sent"]
    return {
        "groups": groups,
        "rates": {
            "delivery_rate": round(groups["delivered"] / sent * 100, 1) if sent else 0,
            "read_rate": round(groups["read"] / sent * 100, 1) if sent else 0,
            "reply_rate": round(groups["replied"] / sent * 100, 1) if sent else 0,
            "reach_rate": round(sent / groups["all"] * 100, 1) if groups["all"] else 0,
        },
        "not_sent_reasons": reasons(CampaignRecipient.skip_reason, NOT_SENT_STATUSES, unsent_only=True),
        "failure_reasons": reasons(CampaignRecipient.error_message, ("failed",)),
    }


def refresh_campaign_counts(campaign):
    actual = actual_recipient_filter()
    base = CampaignRecipient.query.filter_by(tenant_id=campaign.tenant_id, campaign_id=campaign.id).filter(actual)
    counts = dict(db.session.query(CampaignRecipient.status, db.func.count(CampaignRecipient.id)).filter_by(tenant_id=campaign.tenant_id, campaign_id=campaign.id).filter(actual).group_by(CampaignRecipient.status).all())
    campaign.total_count = sum(counts.values())
    campaign.skipped_count = counts.get("skipped", 0)
    campaign.opted_out_count = counts.get("opted_out", 0)
    campaign.eligible_count = base.filter(CampaignRecipient.queued_at.isnot(None)).count()
    campaign.queued_count = sum(counts.get(key, 0) for key in ("queued", "sending", "retry"))
    campaign.sent_count = base.filter(CampaignRecipient.sent_at.isnot(None)).count()
    campaign.delivered_count = base.filter(CampaignRecipient.delivered_at.isnot(None)).count()
    campaign.read_count = base.filter(or_(CampaignRecipient.read_at.isnot(None), CampaignRecipient.reply_count > 0)).count()
    campaign.replied_count = base.filter(CampaignRecipient.reply_count > 0).count()
    campaign.reply_count = campaign.replied_count
    campaign.failed_count = counts.get("failed", 0)
    campaign.opened_count = 0
    return counts


def snapshot_campaign(campaign, user):
    if campaign.recipients and campaign.status not in {"draft", "validated"}:
        return refresh_campaign_counts(campaign)
    CampaignRecipient.query.filter_by(tenant_id=campaign.tenant_id, campaign_id=campaign.id).delete(synchronize_session=False)
    analysis = audience_analysis(user, campaign.audience_filter or {"classification": campaign.audience_type}, campaign.variable_mapping, campaign.template_snapshot)
    now = datetime.utcnow()
    for item in analysis["eligible"]:
        lead = item["lead"]
        db.session.add(CampaignRecipient(
            agency_id=campaign.agency_id, campaign_id=campaign.id, lead_id=lead.id,
            recipient_name=lead.name, recipient_phone=lead.phone, normalized_phone=item["phone"],
            rendered_variables=item["rendered"], status="queued", queued_at=now,
            tenant_id=campaign.tenant_id,
        ))
    for item in analysis["excluded"]:
        lead = item["lead"]
        status = "opted_out" if item["reason"] == "opted_out" else "skipped"
        # Excluded rows are audit records, not send targets. A namespaced key
        # keeps every exclusion visible without violating the one-send-per-phone constraint.
        normalized = f"excluded:{lead.id}:{item['phone'] or 'invalid'}"
        db.session.add(CampaignRecipient(
            agency_id=campaign.agency_id, campaign_id=campaign.id, lead_id=lead.id,
            recipient_name=lead.name, recipient_phone=lead.phone, normalized_phone=normalized,
            rendered_variables=item["rendered"], status=status, skip_reason=item["reason"],
            tenant_id=campaign.tenant_id,
        ))
    campaign.audience_snapshot = {
        "captured_at": now.isoformat(), "total_count": analysis["total_count"],
        "eligible_count": analysis["eligible_count"], "exclusion_reasons": analysis["exclusion_reasons"],
    }
    db.session.flush()
    return refresh_campaign_counts(campaign)


def send_recipient(recipient):
    campaign = recipient.campaign
    if recipient.provider_message_id or recipient.status not in {"queued", "retry"}:
        return False
    if (recipient.tenant_id != campaign.tenant_id
            or (recipient.lead is not None and recipient.lead.tenant_id != campaign.tenant_id)
            or (recipient.customer is not None and recipient.customer.tenant_id != campaign.tenant_id)):
        recipient.status = "failed"
        recipient.error_code = "tenant_mismatch"
        recipient.error_message = "Campaign recipient relationships must belong to the campaign workspace."
        db.session.commit()
        return False
    tenant = db.session.get(Tenant, campaign.tenant_id)
    try:
        require_feature_access(tenant, "campaigns.manage")
        period = datetime.utcnow().strftime("%Y%m")
        usage_transaction = reserve_usage(
            campaign.tenant_id,
            "campaign_contacts",
            1,
            "campaign_contact_attempt",
            f"campaign-contact:{period}:{recipient.normalized_phone}",
            metadata={"campaign_id": campaign.id, "recipient_id": recipient.id},
        )
        # A contact is counted on its first provider attempt. Failed attempts
        # and retries do not charge again because the month/phone key is stable.
        commit_usage(usage_transaction)
        db.session.commit()
    except EntitlementError as exc:
        db.session.rollback()
        recipient = db.session.get(CampaignRecipient, recipient.id)
        recipient.status = "failed"
        recipient.error_code = exc.code
        recipient.error_message = str(exc)
        db.session.commit()
        return False
    now = datetime.utcnow()
    recipient.status = "sending"
    recipient.sending_at = now
    db.session.commit()  # Claim before the network request to prevent double sends.
    values = recipient.rendered_variables or {}
    params = [values[key] for key in sorted(values, key=lambda value: int(value))]
    result = send_whatsapp_template(
        recipient.normalized_phone, campaign.template_name, campaign.template_language,
        params, header_media_id=campaign.media_id if campaign.header_type == "IMAGE" else None,
        tenant_id=campaign.tenant_id,
    )
    person = recipient.lead or recipient.customer
    if person is not None:
        email_body = str(campaign.message_body or "")
        for field in SAFE_LEAD_FIELDS:
            email_body = email_body.replace("{" + field + "}", str(getattr(person, field, None) or ""))
        send_communication_email_copy(
            recipient_email=getattr(person, "email", None),
            subject=campaign.name or "Message from Digidara Technologies",
            body=email_body,
            tenant_id=campaign.tenant_id,
            recipient_type="customer" if recipient.customer_id else "lead",
            recipient_id=recipient.customer_id or recipient.lead_id,
            recipient_name=recipient.recipient_name,
            template_used=f"{campaign.template_name} email copy",
            campaign_id=campaign.id,
        )
    now = datetime.utcnow()
    recipient.provider_response = safe_provider_response(result)
    if result.get("ok") and provider_message_id(result):
        recipient.provider_message_id = provider_message_id(result)
        recipient.status = "accepted"
        recipient.accepted_at = now
        recipient.sent_at = now
        if recipient.lead:
            recipient.lead.last_marketing_message_at = now
        db.session.add(MessageLog(
            campaign_id=campaign.id, recipient_type="lead", recipient_id=recipient.lead_id,
            recipient_name=recipient.recipient_name, recipient_phone=recipient.normalized_phone,
            channel="WhatsApp", message_body=campaign.message_body, status="sent",
            template_used=campaign.template_name, provider_message_id=recipient.provider_message_id,
            provider_status="accepted", provider_response=recipient.provider_response,
            tenant_id=campaign.tenant_id,
        ))
    else:
        recipient.retry_count += 1
        recipient.error_code = str(result.get("error_code") or "")[:80] or None
        recipient.error_message = str(result.get("error") or "WhatsApp send failed")[:1000]
        max_retries = current_app.config.get("CAMPAIGN_MAX_RETRIES", 3)
        if result.get("transient") and recipient.retry_count <= max_retries:
            recipient.status = "retry"
            recipient.next_retry_at = now + timedelta(seconds=min(3600, 30 * (2 ** (recipient.retry_count - 1))))
        else:
            recipient.status = "failed"
    db.session.commit()
    refresh_campaign_counts(campaign)
    db.session.commit()
    return True


def quiet_hours_active(now=None):
    start = current_app.config.get("CAMPAIGN_QUIET_HOURS_START")
    end = current_app.config.get("CAMPAIGN_QUIET_HOURS_END")
    if not start or not end:
        return False
    now = (now or datetime.now()).time()
    start_time = datetime.strptime(start, "%H:%M").time()
    end_time = datetime.strptime(end, "%H:%M").time()
    return start_time <= now < end_time if start_time < end_time else now >= start_time or now < end_time


def process_due_campaigns(limit=None):
    if not current_app.config.get("CAMPAIGN_SEND_ENABLED") or quiet_hours_active():
        return {"processed": 0, "disabled": not current_app.config.get("CAMPAIGN_SEND_ENABLED")}
    now = datetime.utcnow()
    # A crash after Meta accepted a request but before the response was stored
    # is deliberately not auto-retried: avoiding a duplicate send is safer.
    CampaignRecipient.query.filter(
        CampaignRecipient.status == "sending",
        CampaignRecipient.provider_message_id.is_(None),
        CampaignRecipient.sending_at < now - timedelta(minutes=15),
    ).update({
        CampaignRecipient.status: "failed",
        CampaignRecipient.error_code: "send_state_unknown",
        CampaignRecipient.error_message: "Worker stopped while awaiting Meta; reconcile before retrying.",
    }, synchronize_session=False)
    db.session.commit()
    eligible_tenant_ids = [tenant.id for tenant in Tenant.query.all() if plan_service.available(tenant, "campaigns", now=now)]
    Campaign.query.filter(
        Campaign.status.in_(["queued", "sending", "scheduled"]),
        ~Campaign.tenant_id.in_(eligible_tenant_ids),
    ).update({Campaign.status: "paused", Campaign.paused_at: now}, synchronize_session=False)
    db.session.commit()
    if not eligible_tenant_ids:
        return {"processed": 0, "campaigns": 0}
    due = Campaign.query.filter(
        Campaign.tenant_id.in_(eligible_tenant_ids),
        Campaign.status.in_(["queued", "sending", "scheduled"]),
        or_(Campaign.scheduled_at.is_(None), Campaign.scheduled_at <= now),
    ).order_by(Campaign.created_at).all()
    processed = 0
    batch_size = min(int(limit or current_app.config.get("CAMPAIGN_BATCH_SIZE", 25)), 250)
    for campaign in due:
        if campaign.status == "scheduled":
            campaign.status = "queued"
        campaign.status = "sending"
        campaign.started_at = campaign.started_at or now
        db.session.commit()
        recipients = CampaignRecipient.query.filter(
            CampaignRecipient.campaign_id == campaign.id,
            or_(CampaignRecipient.status == "queued", and_(CampaignRecipient.status == "retry", CampaignRecipient.next_retry_at <= now)),
        ).order_by(CampaignRecipient.id).limit(batch_size - processed).all()
        for recipient in recipients:
            send_recipient(recipient)
            processed += 1
            if current_app.config.get("CAMPAIGN_DELAY_MS", 0):
                time.sleep(current_app.config["CAMPAIGN_DELAY_MS"] / 1000)
            if processed >= batch_size:
                break
        counts = refresh_campaign_counts(campaign)
        pending = sum(counts.get(key, 0) for key in ("queued", "sending", "retry"))
        if not pending:
            campaign.status = "completed"
            campaign.completed_at = datetime.utcnow()
            campaign.sent_at = campaign.sent_at or campaign.completed_at
        db.session.commit()
        if processed >= batch_size:
            break
    return {"processed": processed, "campaigns": len(due)}


def event_time(value):
    try:
        return datetime.utcfromtimestamp(int(value))
    except (TypeError, ValueError, OSError):
        return datetime.utcnow()


def store_event(raw, event_type, provider_id, recipient=None, timestamp=None):
    serialized = json.dumps(raw, sort_keys=True, separators=(",", ":"), ensure_ascii=False, default=str)
    event_hash = hashlib.sha256(f"{event_type}:{provider_id}:{serialized}".encode()).hexdigest()
    if MessageEvent.query.filter_by(event_hash=event_hash).first():
        return None
    event = MessageEvent(
        agency_id=recipient.agency_id if recipient else configured_agency_id(),
        provider_message_id=provider_id or None,
        campaign_recipient_id=recipient.id if recipient else None,
        event_type=event_type, event_timestamp=timestamp or datetime.utcnow(),
        raw_event=raw, event_hash=event_hash,
        tenant_id=recipient.tenant_id if recipient else current_tenant_id(),
    )
    db.session.add(event)
    return event


def recipient_for_reply_phone(phone, business_phone_number_id, tenant_id=None):
    """Most recent campaign recipient for a reply that didn't quote a message.

    Phone numbers are not unique across tenants. Limit the match to the
    tenant(s) whose WhatsApp business number received the reply; if that
    can't be told, only accept a match that is unambiguous across tenants."""
    query = CampaignRecipient.query.filter_by(normalized_phone=phone)
    if tenant_id is not None:
        query = query.filter_by(tenant_id=tenant_id)
    owners = [row.tenant_id for row in CompanySettings.query.filter(
        CompanySettings.whatsapp_phone_number_id == business_phone_number_id,
    ).all()] if business_phone_number_id else []
    if owners:
        query = query.filter(CampaignRecipient.tenant_id.in_(owners))
    elif query.with_entities(CampaignRecipient.tenant_id).distinct().count() > 1:
        return None
    return query.order_by(CampaignRecipient.accepted_at.desc(), CampaignRecipient.id.desc()).first()


def process_webhook_payload(payload, tenant_id=None):
    processed = 0
    for entry in payload.get("entry", []):
        for change in entry.get("changes", []):
            value = change.get("value") or {}
            for status_event in value.get("statuses", []):
                provider_id = str(status_event.get("id") or "")
                status = str(status_event.get("status") or "").lower()
                recipient_query = CampaignRecipient.query.filter_by(provider_message_id=provider_id)
                if tenant_id is not None: recipient_query = recipient_query.filter_by(tenant_id=tenant_id)
                recipient = recipient_query.first()
                when = event_time(status_event.get("timestamp"))
                changed = False
                if recipient and store_event(status_event, status, provider_id, recipient, when):
                    if status == "failed":
                        error = (status_event.get("errors") or [{}])[0]
                        recipient.status = "failed"
                        recipient.error_code = str(error.get("code") or "")[:80] or None
                        recipient.error_message = str(error.get("title") or error.get("message") or "Delivery failed")[:1000]
                    elif status in DELIVERY_RANK and DELIVERY_RANK[status] >= DELIVERY_RANK.get(recipient.status, 0):
                        recipient.status = status
                        setattr(recipient, f"{status}_at", when)
                        # Meta can skip or reorder events; a read message was
                        # also sent and delivered, so fill earlier milestones.
                        for earlier in ("sent", "delivered"):
                            if DELIVERY_RANK[earlier] < DELIVERY_RANK[status] and status in ("delivered", "read") and getattr(recipient, f"{earlier}_at") is None:
                                setattr(recipient, f"{earlier}_at", when)
                    recipient.last_event_at = when
                    refresh_campaign_counts(recipient.campaign)
                    changed = True

                log_query = MessageLog.query.filter_by(provider_message_id=provider_id, channel="WhatsApp")
                if tenant_id is not None:
                    log_query = log_query.filter_by(tenant_id=tenant_id)
                for message_log in log_query.all():
                    current_status = str(message_log.provider_status or message_log.status or "").lower()
                    message_log.provider_response = json.dumps(
                        status_event, ensure_ascii=False, default=str,
                    )[:16000]
                    if status == "failed":
                        error = (status_event.get("errors") or [{}])[0]
                        detail = str(
                            (error.get("error_data") or {}).get("details")
                            or error.get("title") or error.get("message") or "Delivery failed"
                        )
                        code = str(error.get("code") or "").strip()
                        message_log.status = "failed"
                        message_log.provider_status = "failed"
                        message_log.error_message = (
                            f"Meta error {code}: {detail}" if code else detail
                        )[:1000]
                        changed = True
                    elif status in DELIVERY_RANK and DELIVERY_RANK[status] >= DELIVERY_RANK.get(current_status, 0):
                        message_log.status = status
                        message_log.provider_status = status
                        message_log.error_message = None
                        changed = changed or status != current_status
                if changed:
                    processed += 1
            for message in value.get("messages", []):
                phone = normalize_phone(message.get("from"))
                provider_id = str(message.get("id") or "")
                context_id = str((message.get("context") or {}).get("id") or "")
                recipient_query = CampaignRecipient.query.filter_by(provider_message_id=context_id)
                if tenant_id is not None: recipient_query = recipient_query.filter_by(tenant_id=tenant_id)
                recipient = recipient_query.first() if context_id else None
                if not recipient and phone:
                    recipient = recipient_for_reply_phone(phone, str((value.get("metadata") or {}).get("phone_number_id") or ""), tenant_id=tenant_id)
                if not recipient or not store_event(message, "reply", provider_id, recipient, event_time(message.get("timestamp"))):
                    continue
                text = str((message.get("text") or {}).get("body") or "").strip()
                when = event_time(message.get("timestamp"))
                recipient.status = "replied"
                recipient.replied_at = recipient.replied_at or when
                recipient.last_reply_at = when
                recipient.last_reply_text = text[:4000]
                recipient.last_event_at = when
                recipient.reply_count += 1
                lead = recipient.lead
                opted_out = text.upper().strip(" .!?") in OPT_OUT_WORDS
                if opted_out and lead:
                    lead.opted_out = True
                    lead.opted_out_at = when
                    lead.opted_out_reason = text[:255]
                    cancel_followups(lead, "WhatsApp marketing opt-out", actor_id=lead.assigned_to)
                    recipient.status = "opted_out"
                db.session.add(MessageLog(
                    campaign_id=recipient.campaign_id, recipient_type="lead", recipient_id=recipient.lead_id,
                    recipient_name=recipient.recipient_name, recipient_phone=phone, channel="WhatsApp",
                    message_body=text, status="sent", provider_message_id=provider_id,
                    provider_status="received", template_used=recipient.campaign.template_name,
                    tenant_id=recipient.tenant_id,
                ))
                if lead:
                    db.session.add(ActivityLog(
                        user_id=lead.assigned_to, action="campaign_reply_received" if not opted_out else "whatsapp_opt_out_received",
                        entity_type="lead", entity_id=lead.id, entity_name=lead.name,
                        meta=f"campaign:{recipient.campaign_id}",
                        tenant_id=lead.tenant_id,
                    ))
                    notify_user_and_admins(
                        lead.assigned_to,
                        lead.tenant_id,
                        "campaign_reply",
                        f"WhatsApp reply from {lead.name}",
                        ("Opted out: " if opted_out else "") + text[:500],
                    )
                refresh_campaign_counts(recipient.campaign)
                processed += 1
    db.session.commit()
    return {"processed": processed}
