from datetime import date, timedelta
from flask import Blueprint, Response, current_app, jsonify, request
import base64
import binascii
import csv
import io
import uuid
from extensions import db
from sqlalchemy import and_, or_
from models import ActivityLog, CompanySettings, Customer, CustomerDocument, CustomerNote, Lead, MessageLog, Task
from permissions import has_permission
from services.ai_followup_service import cancel_followups
from services.email_service import send_email
from services.google_reviews_service import find_customer_review
from services.whatsapp_service import send_whatsapp
from services.lead_customization_service import apply_custom_values, config_for_tenant, validate_custom_values
from services.customer_document_storage import read_document, remove_document, store_document
from services.document_validation import DocumentRejected, safe_download_mime, validate_document
from security import attachment_disposition, clean_filename, throttle_export
from services.entitlement_service import require_feature
from services.entitlement_service import EntitlementError
from services.usage_meter_service import commit as commit_usage, reserve as reserve_usage
from .utils import csv_safe, current_tenant_id, current_user, log_activity, permission_required, parse_date, tenant_get_or_404, update_model

bp = Blueprint("customers", __name__, url_prefix="/api/customers")
ALLOWED = ["lead_id", "name", "phone", "email", "company", "service", "value", "status", "assigned_to", "notes", "rating"]


def validate_customer_references(data, tenant_id):
    from models import User
    for field, model in (("lead_id", Lead), ("assigned_to", User)):
        if field not in data:
            continue
        value = data[field]
        if field == "assigned_to" and value is None:
            continue
        if isinstance(value, bool):
            return "Invalid customer relationship."
        try:
            record_id = int(value)
        except (TypeError, ValueError):
            return "Invalid customer relationship."
        if str(record_id) != str(value) or not model.query.filter_by(id=record_id, tenant_id=tenant_id).first():
            return "Customer relationships must belong to this workspace."
    return None


def message_status(result):
    if result.get("ok"):
        return "sent"
    if result.get("skipped"):
        return "skipped"
    return "failed"


def normalize_rating(customer):
    if customer.rating in ("", None):
        customer.rating = None
        return
    try:
        customer.rating = max(1, min(5, int(customer.rating)))
    except (TypeError, ValueError):
        customer.rating = None


def scoped():
    user = current_user()
    q = Customer.query.filter(Customer.tenant_id == current_tenant_id(), Customer.lead_id.isnot(None))
    return q if has_permission(user, "leads", "assign") else q.filter(Customer.assigned_to == user.id)


def needs_contact_filter():
    cutoff = date.today() - timedelta(days=7)
    return and_(
        Customer.status.in_(["active", "followup"]),
        or_(Customer.last_contact.is_(None), Customer.last_contact <= cutoff),
    )


def customer_segment_predicates():
    """Classify converted leads using both legacy categories and form data."""
    form_key = db.func.lower(db.func.coalesce(Lead.lead_form_key, ""))
    service = db.func.lower(db.func.coalesce(Lead.service, ""))
    lead_type = db.func.lower(db.func.coalesce(Lead.lead_type, ""))
    has_internship = and_(Lead.internship_name.isnot(None), db.func.trim(Lead.internship_name) != "")
    has_course = and_(Lead.course_name.isnot(None), db.func.trim(Lead.course_name) != "")
    has_project = and_(Lead.business_requirement.isnot(None), db.func.trim(Lead.business_requirement) != "")
    internship = or_(
        Lead.lead_category == "internship",
        has_internship,
        form_key.like("%internship%"),
        lead_type.like("%internship%"),
        service.like("%internship%"),
    )
    project = or_(
        Lead.lead_category.in_(["business", "project", "client_project"]),
        has_project,
        form_key.like("%project%"),
        form_key.like("%business%"),
    )
    course = and_(
        or_(Lead.lead_category == "course", has_course, form_key.like("%course%")),
        ~internship,
        ~project,
    )
    return {"course": course, "internship": internship, "project": project}


def apply_segment(q, segment):
    if not segment or segment == "all":
        return q
    q = q.join(Lead, Lead.id == Customer.lead_id)
    predicates = customer_segment_predicates()
    if segment == "academic":
        return q.filter(or_(predicates["course"], predicates["internship"]))
    if segment in predicates:
        return q.filter(predicates[segment])
    return q.filter(Lead.lead_category == segment)


def apply_customer_filters(q):
    from services.lead_customization_service import apply_custom_filters
    q = apply_custom_filters(q, Customer, config_for_tenant(current_tenant_id()), "customers", request.args)
    q = apply_segment(q, request.args.get("segment"))
    if request.args.get("status"):
        q = q.filter(Customer.status == request.args["status"])
    if request.args.get("attention") == "contact_overdue":
        q = q.filter(needs_contact_filter())
    return q


def customer_rows(rows):
    lead_ids = [row.lead_id for row in rows if row.lead_id]
    leads = {lead.id: lead for lead in Lead.query.filter(Lead.tenant_id == current_tenant_id(), Lead.id.in_(lead_ids)).all()} if lead_ids else {}
    return [row.to_dict() | {
        "lead_category": leads[row.lead_id].lead_category if row.lead_id in leads else None,
        "interest": lead_interest(leads.get(row.lead_id), row.service),
    } for row in rows]


def lead_interest(lead, fallback):
    if not lead:
        return fallback
    if lead.lead_category == "course":
        return lead.course_name or lead.service or fallback
    if lead.lead_category == "internship":
        return lead.internship_name or lead.service or fallback
    return lead.service or fallback


def customer_health(customer, lead, tasks, messages):
    open_tasks = [task for task in tasks if task.status != "done"]
    overdue_tasks = [
        task for task in open_tasks
        if task.due_date and task.due_date < date.today()
    ]
    score = 50
    score += {"active": 10, "followup": -5, "inactive": -20}.get(customer.status, 0)
    if customer.rating:
        score += (customer.rating - 3) * 5
    if customer.last_contact:
        days_since_contact = max(0, (date.today() - customer.last_contact).days)
        if days_since_contact <= 7:
            score += 20
        elif days_since_contact <= 30:
            score += 8
        elif days_since_contact <= 60:
            score -= 5
        else:
            score -= 15
    else:
        days_since_contact = None
        score -= 10
    if overdue_tasks:
        score -= min(25, len(overdue_tasks) * 8)
    elif open_tasks:
        score += min(5, len(open_tasks) * 2)
    score += min(10, len(messages) * 2) if messages else -5
    if lead and lead.status == "won":
        score += 5
    score = max(0, min(100, score))
    if score >= 80:
        label = "healthy"
    elif score >= 55:
        label = "watch"
    else:
        label = "risk"
    return {
        "score": score,
        "label": label,
        "open_tasks": len(open_tasks),
        "overdue_tasks": len(overdue_tasks),
        "message_count": len(messages),
        "days_since_contact": days_since_contact,
    }


def customer_summary(customer, lead, health, messages, tasks):
    source = lead.source if lead else "direct"
    latest_message = messages[0].sent_at.isoformat() if messages else "no recent communication"
    next_task = next((task for task in tasks if task.status != "done"), None)
    next_action = next_task.title if next_task else "No pending task"
    return {
        "headline": f"{customer.name} is a {customer.status} customer for {customer.service}.",
        "relationship": f"Originated from {source}; relationship health is {health['label']} at {health['score']}%.",
        "engagement": f"{health['message_count']} logged messages; latest activity: {latest_message}.",
        "next_action": next_action,
    }


def timeline_item(kind, title, body, timestamp, meta=None):
    return {
        "kind": kind,
        "title": title,
        "body": body,
        "timestamp": timestamp.isoformat() if hasattr(timestamp, "isoformat") else timestamp,
        "meta": meta or {},
    }


@bp.get("/")
@permission_required("customers", "view")
def list_customers():
    try:
        q = apply_customer_filters(scoped())
    except ValueError as exc:
        return jsonify({"message": str(exc)}), 400
    page = int(request.args.get("page", 1))
    items = q.order_by(Customer.created_at.desc()).paginate(page=page, per_page=25, error_out=False)
    return jsonify({"items": customer_rows(items.items), "total": items.total, "page": page, "pages": items.pages})


@bp.get("/overview")
@permission_required("customers", "view")
def customer_overview():
    base = scoped()
    count = lambda query: query.with_entities(db.func.count(Customer.id)).scalar() or 0
    return jsonify({
        "total": count(base),
        "active": count(base.filter(Customer.status == "active")),
        "followup": count(base.filter(Customer.status == "followup")),
        "inactive": count(base.filter(Customer.status == "inactive")),
        "contact_overdue": count(base.filter(needs_contact_filter())),
        "segments": {
            "academic": count(apply_segment(base, "academic")),
            "course": count(apply_segment(base, "course")),
            "internship": count(apply_segment(base, "internship")),
            "project": count(apply_segment(base, "project")),
        },
    })


@bp.get("/export")
@permission_required("customers", "export")
@throttle_export
def export_customers():
    from services.lead_customization_service import all_entity_fields, display_custom_value
    try:
        rows = apply_customer_filters(scoped()).order_by(Customer.created_at.desc()).all()
    except ValueError as exc:
        return jsonify({"message": str(exc)}), 400
    output = io.StringIO()
    columns = [
        ("id", "id"), ("name", "name"), ("phone", "phone"),
        ("email", "email"), ("company", "company"), ("service", "service"),
        ("status", "status"), ("rating", "rating"),
        ("last_contact", "last_contact"), ("assigned_name", "Assigned Staff"),
        ("created_at", "created_at"),
    ]
    definitions = [field for field in all_entity_fields(config_for_tenant(current_tenant_id()), "customers") if field.get("show_table") and field.get("active", True)]
    labels = [label for _, label in columns] + [field["label"] for field in definitions]
    writer = csv.writer(output)
    writer.writerow(labels)
    for customer in rows:
        data = customer.to_dict()
        data["assigned_name"] = data.get("assigned_name") or "Unassigned"
        writer.writerow([csv_safe(data.get(field)) for field, _ in columns] + [csv_safe(display_custom_value(field, data.get("custom_fields", {}).get(field["key"]))) for field in definitions])
    log_activity(current_user().id, "customers_exported", "customer")
    db.session.commit()
    return Response(
        "\ufeff" + output.getvalue(),
        content_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": attachment_disposition("customers.csv")},
    )


@bp.post("/")
@permission_required("customers", "create")
def create_customer():
    data = request.get_json() or {}
    error = validate_customer_references(data, current_tenant_id())
    if error:
        return jsonify({"message": error}), 400
    if not data.get("lead_id"):
        return jsonify({"message": "Customers are created only when a lead status changes to won."}), 400
    lead = tenant_get_or_404(Lead, data["lead_id"])
    if lead.status != "won":
        return jsonify({"message": "Lead must be won before it can become a customer."}), 400
    existing = Customer.query.filter_by(tenant_id=lead.tenant_id, lead_id=lead.id).first()
    if existing:
        return jsonify(existing.to_dict()), 200
    data |= {k: getattr(lead, k) for k in ["name", "phone", "email", "company", "service", "assigned_to", "notes"]}
    customer = update_model(Customer(tenant_id=lead.tenant_id), data, ALLOWED)
    try:
        validate_custom_values(data, config_for_tenant(current_tenant_id()), "customers")
    except ValueError as exc:
        return jsonify({"message": str(exc)}), 400
    apply_custom_values(customer, {"custom_fields": data["custom_fields"]})
    normalize_rating(customer)
    if data.get("last_contact"):
        customer.last_contact = parse_date(data["last_contact"])
    try:
        usage_transaction = reserve_usage(
            current_tenant_id(), "records", 1, "customer_create",
            f"customer_create:{request.headers.get('Idempotency-Key') or uuid.uuid4().hex}",
            created_by=current_user().id,
        )
    except EntitlementError as exc:
        db.session.rollback()
        return exc.response()
    db.session.add(customer)
    db.session.flush()
    cancel_followups(lead, "Lead converted to customer", current_user().id)
    log_activity(current_user().id, "customer_created", "customer", customer.id, customer.name)
    commit_usage(usage_transaction, count_usage=False)
    db.session.commit()
    return jsonify(customer.to_dict()), 201


@bp.get("/<int:id>")
@permission_required("customers", "view")
def detail(id):
    return jsonify(scoped().filter_by(id=id).first_or_404().to_dict())


@bp.get("/<int:id>/360")
@permission_required("customers", "view")
@require_feature("customers.customer_360")
def customer_360(id):
    customer = scoped().filter_by(id=id).first_or_404()
    lead = Lead.query.filter_by(id=customer.lead_id, tenant_id=customer.tenant_id).first() if customer.lead_id else None
    messages = MessageLog.query.filter_by(
        tenant_id=customer.tenant_id,
        recipient_type="customer",
        recipient_id=customer.id,
    ).order_by(MessageLog.sent_at.desc()).limit(20).all()
    task_query = Task.query.filter(
        Task.tenant_id == customer.tenant_id,
        (Task.related_type == "customer") & (
            (Task.related_id == customer.id) | (Task.related_name == customer.name)
        )
    )
    if not has_permission(current_user(), "tasks", "assign"):
        task_query = task_query.filter(Task.assigned_to == current_user().id)
    tasks = task_query.order_by(Task.due_date.is_(None), Task.due_date.asc(), Task.created_at.desc()).limit(20).all()
    activity = ActivityLog.query.filter(
        ActivityLog.tenant_id == customer.tenant_id,
        ((ActivityLog.entity_type == "customer") & (ActivityLog.entity_id == customer.id))
        | ((ActivityLog.entity_type == "lead") & (ActivityLog.entity_id == customer.lead_id))
    ).order_by(ActivityLog.created_at.desc()).limit(20).all()
    notes = CustomerNote.query.filter_by(tenant_id=customer.tenant_id, customer_id=customer.id).order_by(CustomerNote.created_at.desc()).limit(20).all()
    documents = CustomerDocument.query.filter_by(tenant_id=customer.tenant_id, customer_id=customer.id).order_by(CustomerDocument.created_at.desc()).limit(20).all()

    health = customer_health(customer, lead, tasks, messages)
    timeline = []
    if lead:
        timeline.append(timeline_item(
            "lead",
            "Lead converted",
            f"{lead.name} moved through the {lead.source} source as a {lead.tag} lead.",
            lead.updated_at or lead.created_at,
            {"status": lead.status, "source": lead.source},
        ))
    timeline.extend([
        timeline_item("message", f"{message.channel} {message.status}", message.message_body, message.sent_at, {
            "template": message.template_used,
            "status": message.status,
        })
        for message in messages[:8]
    ])
    timeline.extend([
        timeline_item("note", f"{note.note_type.title()} note", note.note, note.created_at, {
            "user": note.user.name if note.user else None,
        })
        for note in notes[:8]
    ])
    timeline.extend([
        timeline_item("document", "Document attached", doc.file_name, doc.created_at, {"size": doc.file_size})
        for doc in documents[:8]
    ])
    timeline.extend([
        timeline_item("task", task.title, task.notes or task.related_name or task.priority, task.due_date or task.created_at, {
            "status": task.status,
            "priority": task.priority,
        })
        for task in tasks[:8]
    ])
    timeline.extend([
        timeline_item("activity", row.action.replace("_", " ").title(), row.entity_name, row.created_at)
        for row in activity[:8]
    ])
    timeline = sorted(
        timeline,
        key=lambda item: item["timestamp"] or "",
        reverse=True,
    )[:20]

    return jsonify({
        "customer": customer.to_dict(),
        "lead": lead.to_dict() if lead else None,
        "health": health,
        "ai_summary": customer_summary(customer, lead, health, messages, tasks),
        "messages": [message.to_dict() for message in messages],
        "tasks": [task.to_dict() for task in tasks],
        "activity": [row.to_dict() for row in activity],
        "notes": [row.to_dict() for row in notes],
        "documents": [row.to_dict() for row in documents],
        "timeline": timeline,
    })


@bp.post("/<int:id>/notes")
@permission_required("customers", "update")
def add_note(id):
    customer = scoped().filter_by(id=id).first_or_404()
    data = request.get_json() or {}
    if not data.get("note"):
        return jsonify({"message": "Note is required"}), 400
    note = CustomerNote(customer_id=customer.id, user_id=current_user().id, note=data["note"], note_type=data.get("note_type") or "general", tenant_id=customer.tenant_id)
    db.session.add(note)
    log_activity(current_user().id, "customer_note_added", "customer", customer.id, customer.name)
    db.session.commit()
    return jsonify(note.to_dict()), 201


@bp.post("/<int:id>/documents")
@permission_required("customers", "update")
def add_document(id):
    customer = scoped().filter_by(id=id).first_or_404()
    data = request.get_json() or {}
    content = data.get("content_base64") or ""
    if not isinstance(content, str) or not isinstance(data.get("file_name"), str) or not data["file_name"].strip():
        return jsonify({"message": "File name and content are required"}), 400
    max_bytes = current_app.config["CUSTOMER_DOCUMENT_MAX_BYTES"]
    if len(content) > ((max_bytes + 2) // 3) * 4:
        return jsonify({"message": "Document exceeds the configured upload limit"}), 413
    try:
        decoded = base64.b64decode(content, validate=True)
    except (ValueError, binascii.Error):
        return jsonify({"message": "Document content must be valid base64"}), 400
    if not decoded:
        return jsonify({"message": "File name and content are required"}), 400
    if len(decoded) > max_bytes:
        return jsonify({"message": "Document exceeds the configured upload limit"}), 413
    try:
        declared_size = int(data.get("file_size"))
    except (TypeError, ValueError):
        return jsonify({"message": "Document size must match its content"}), 400
    if declared_size != len(decoded):
        return jsonify({"message": "Document size must match its content"}), 400
    file_name = clean_filename(data["file_name"])
    try:
        mime_type = validate_document(file_name, decoded)
    except DocumentRejected as error:
        return jsonify({"message": str(error)}), error.status
    description = data.get("description")
    if description is not None and not isinstance(description, str):
        return jsonify({"message": "Description must be text"}), 400
    try:
        usage_transaction = reserve_usage(
            current_tenant_id(), "storage_bytes", len(decoded), "customer_document_upload",
            f"customer_document:{request.headers.get('Idempotency-Key') or uuid.uuid4().hex}",
            created_by=current_user().id,
        )
    except EntitlementError as exc:
        db.session.rollback()
        return exc.response()
    storage_key = store_document(decoded)
    document = CustomerDocument(
        customer_id=customer.id,
        user_id=current_user().id,
        file_name=file_name,
        mime_type=mime_type,
        file_size=len(decoded),
        storage_key=storage_key,
        description=(description or None) and description[:1000],
        tenant_id=customer.tenant_id,
    )
    try:
        db.session.add(document)
        log_activity(current_user().id, "customer_document_added", "customer", customer.id, customer.name)
        commit_usage(usage_transaction, count_usage=False)
        db.session.commit()
    except Exception:
        db.session.rollback()
        remove_document(storage_key)
        raise
    return jsonify(document.to_dict()), 201


@bp.get("/<int:id>/documents/<int:document_id>")
@permission_required("customers", "view")
def download_document(id, document_id):
    customer = scoped().filter_by(id=id).first_or_404()
    document = CustomerDocument.query.filter_by(id=document_id, customer_id=id, tenant_id=customer.tenant_id).first_or_404()
    content = read_document(document.storage_key) if document.storage_key else base64.b64decode(document.content_base64)
    return Response(content, mimetype=safe_download_mime(document.file_name), headers={
        "Content-Disposition": attachment_disposition(document.file_name, "document"),
        # Even if a legacy upload contains active content, never let it run.
        "Content-Security-Policy": "default-src 'none'; sandbox",
        "X-Content-Type-Options": "nosniff",
        "Cache-Control": "private, no-store",
    })


@bp.put("/<int:id>")
@permission_required("customers", "update")
def update(id):
    customer = scoped().filter_by(id=id).first_or_404()
    data = request.get_json() or {}
    for field in ("name", "phone", "service"):
        if field in data and not str(data[field] or "").strip():
            return jsonify({"message": f"{field.replace('_', ' ').title()} is required."}), 400
    for field in ("name", "phone", "email", "company", "service", "notes"):
        if field in data:
            value = data[field]
            data[field] = value.strip() if isinstance(value, str) else value
    if "status" in data and data["status"] not in {"active", "followup", "inactive"}:
        return jsonify({"message": "Select a valid relationship status."}), 400
    error = validate_customer_references(data, customer.tenant_id)
    if error:
        return jsonify({"message": error}), 400
    try:
        validate_custom_values(data, config_for_tenant(current_tenant_id()), "customers", existing=customer)
    except ValueError as exc:
        return jsonify({"message": str(exc)}), 400
    update_model(customer, data, ALLOWED)
    if "custom_fields" in data:
        apply_custom_values(customer, {"custom_fields": data["custom_fields"]})
    normalize_rating(customer)
    if "last_contact" in data:
        try:
            customer.last_contact = parse_date(data["last_contact"]) if data["last_contact"] else None
        except (TypeError, ValueError):
            return jsonify({"message": "Last contacted must be a valid date."}), 400
    log_activity(current_user().id, "customer_updated", "customer", customer.id, customer.name)
    db.session.commit()
    return jsonify(customer.to_dict())


@bp.post("/<int:id>/send-review")
@permission_required("customers", "send_review")
def send_review(id):
    customer = scoped().filter_by(id=id).first_or_404()
    settings = CompanySettings.query.filter_by(tenant_id=customer.tenant_id).first()
    review_url = settings.google_review_url if settings and settings.google_review_url else "https://g.page/r/CXarerFSXX1qEBM/review"
    body = f"Hi {customer.name}, thank you for choosing Digidara Technologies for {customer.service}. Please share your Google review here: {review_url}"
    email_subject = "Share your review for Digidara Technologies"
    whatsapp_result = send_whatsapp(customer.phone, body)
    db.session.add(MessageLog(recipient_type="customer", recipient_id=customer.id, recipient_name=customer.name, channel="WhatsApp", message_body=body, template_used="Google review request", status=message_status(whatsapp_result), tenant_id=customer.tenant_id))
    email_result = send_email(customer.email, email_subject, f"<p>{body}</p>")
    db.session.add(MessageLog(recipient_type="customer", recipient_id=customer.id, recipient_name=customer.name, channel="Email", message_body=body, template_used="Google review request", status=message_status(email_result), tenant_id=customer.tenant_id))
    log_activity(current_user().id, "google_review_request_sent", "customer", customer.id, customer.name)
    db.session.commit()
    return jsonify({"message": "Review request queued", "review_url": review_url}), 201


@bp.post("/<int:id>/sync-review")
@permission_required("customers", "sync_review")
def sync_review(id):
    customer = scoped().filter_by(id=id).first_or_404()
    result = find_customer_review(customer)
    if not result.get("ok"):
        return jsonify(result), 400
    if not result.get("matched"):
        return jsonify({
            "message": "No matching Google review found for this customer name yet.",
            "place_rating": result.get("place_rating"),
            "user_ratings_total": result.get("user_ratings_total"),
        }), 404
    customer.rating = result["rating"]
    log_activity(current_user().id, "google_review_rating_synced", "customer", customer.id, customer.name)
    db.session.commit()
    return jsonify({"customer": customer.to_dict(), "review": result})


@bp.delete("/<int:id>")
@permission_required("customers", "delete")
def delete(id):
    customer = scoped().filter_by(id=id).first_or_404()
    lead = Lead.query.filter_by(id=customer.lead_id, tenant_id=customer.tenant_id).first()
    customer_name = customer.name
    if lead:
        # Customers are generated from Won leads. Reopen the source lead so a
        # deleted customer is not silently recreated, and preserve message
        # history by moving it back to that lead.
        lead.status = "qualified"
        from routes.leads import remove_reopened_lead_customer
        remove_reopened_lead_customer(lead)
    else:
        db.session.delete(customer)
    log_activity(current_user().id, "customer_deleted", "customer", id, customer_name, "Source lead reopened as qualified")
    db.session.commit()
    return jsonify({"message": "Customer deleted and source lead reopened"})
