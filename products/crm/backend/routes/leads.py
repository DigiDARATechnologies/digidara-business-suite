from datetime import datetime, time, timedelta
import uuid
from flask import Blueprint, jsonify, request, abort
from sqlalchemy import func, or_, and_
from extensions import db
from models import (
    AIFollowUpHistory, AIFollowUpPromptLog, ActivityLog, CampaignRecipient,
    CommunicationSummary, Customer, CustomerDocument, CustomerNote, Lead,
    MessageLog, Student, Task, User,
)
from permissions import has_permission
from services.ai_followup_service import cancel_followups, is_stop_status
from services.email_service import send_email
from services.lead_acknowledgement_service import send_customer_conversion_welcome, send_lead_acknowledgement
from services.lead_assignment_service import send_lead_assignment_notification
from services.lead_scoring_service import lead_scoring_signature, rescore_if_changed, score_and_apply_lead
from services.lead_scoring_service import classify_and_apply_lead_type
from services.lead_customization_service import (
    is_lost_status, status_keys_by_type,
    apply_custom_values, config_for_tenant, customization_enabled, form_for_key, validate_manual_lead,
    apply_custom_filters,
)
from services.lead_identity_service import (
    DuplicateLeadError, ensure_unique_lead_identity, normalize_email, normalize_phone,
)
from services.lost_reason_service import canonical_lost_reason, validate_lost_reason
from services.whatsapp_service import send_whatsapp
from services.workflow_service import run_lead_workflows
from services.usage_meter_service import commit as commit_usage, meter_ai, reserve as reserve_usage
from services.entitlement_service import EntitlementError
from security import attachment_disposition, throttle_export
from .utils import current_tenant_id, current_user, log_activity, permission_required, parse_date, parse_datetime, update_model

bp = Blueprint("leads", __name__, url_prefix="/api/leads")
ALLOWED = [
    "name", "phone", "email", "company", "service", "lead_category", "qualification",
    "program_duration", "course_name", "internship_name", "business_name",
    "business_requirement", "source", "tag", "status", "deal_value", "probability",
    "expected_close_date", "lost_reason", "lost_reason_detail", "assigned_to", "notes", "city",
    "destination", "travel_date", "marketing_opt_in", "marketing_opt_in_at",
    "marketing_opt_in_source", "whatsapp_opt_in", "opted_out", "opted_out_at",
    "opted_out_reason"
]
IST_OFFSET = timedelta(hours=5, minutes=30)
CSV_REQUIRED_KEYS = {"name", "phone"}


def reserve_record_capacity(quantity, operation):
    key = request.headers.get("Idempotency-Key") or uuid.uuid4().hex
    try:
        return reserve_usage(
            current_tenant_id(), "records", quantity, operation, f"{operation}:{key}",
            created_by=current_user().id,
        ), None
    except EntitlementError as exc:
        db.session.rollback()
        return None, exc.response()


def csv_active_option_key(value, options, row_number, field_label):
    """Resolve an import value by active option key or label with an actionable error."""
    raw_value = str(value or "").strip()
    active_options = [option for option in options if option.get("active")]
    matches = [
        option["key"] for option in active_options
        if raw_value == str(option["key"])
        or raw_value.casefold() == str(option.get("label") or "").strip().casefold()
    ]
    if len(matches) == 1:
        return matches[0]

    valid_values = ", ".join(
        f"{option.get('label') or option['key']} ({option['key']})"
        for option in active_options
    )
    if len(matches) > 1:
        problem = f'"{raw_value}" matches more than one active option'
    else:
        problem = f'"{raw_value}" is not an active option'
    raise ValueError(
        f"Row {row_number}, column '{field_label}': {problem}. "
        f"Use one of: {valid_values or 'no active options are configured'}"
    )


def csv_template_header(field):
    """Return one human-readable label for a downloaded CSV column."""
    required = " *" if field.get("required") else ""
    return f"{field['label']}{required}"


def csv_import_field(field):
    """Apply CSV-only requiredness without changing the configured lead form."""
    return {**field, "required": field["key"] in CSV_REQUIRED_KEYS}


def csv_import_form(config, form_key):
    """Require the exact enabled form selected by the user; never fall back."""
    requested = str(form_key or "").strip()
    if not requested:
        return None
    return next(
        (form for form in config.get("forms", []) if form.get("key") == requested and form.get("enabled")),
        None,
    )


def csv_assignee_id(value):
    """Resolve an assignee by active tenant staff ID, email, or display name."""
    raw_value = str(value or "").strip()
    if not raw_value:
        return None

    candidates = User.query.filter(
        User.tenant_id == current_tenant_id(),
        User.is_active == 1,
    ).all()
    matches = []
    for candidate in candidates:
        if not assignable_staff(candidate.id):
            continue
        if raw_value.isdigit() and candidate.id == int(raw_value):
            matches.append(candidate)
            continue
        if raw_value.casefold() in {
            str(candidate.email or "").strip().casefold(),
            str(candidate.name or "").strip().casefold(),
        }:
            matches.append(candidate)

    if len(matches) == 1:
        return matches[0].id

    if len(matches) > 1:
        raise ValueError(
            f"Column 'Assigned Staff': '{raw_value}' matches multiple active staff members. "
            "Use the staff member's email address or numeric ID."
        )

    available = ", ".join(
        f"{candidate.name} ({candidate.email})"
        for candidate in candidates
        if assignable_staff(candidate.id)
    )
    raise ValueError(
        f"Column 'Assigned Staff': '{raw_value}' does not match an active non-admin staff member in this business account. "
        f"Use an active staff name, email address, or numeric ID. Available staff: {available or 'none; add an active staff member first'}"
    )


def csv_header_key(value, definitions):
    """Resolve identifiers plus current and legacy downloaded labels."""
    raw_value = str(value or "").replace("\ufeff", "").strip()
    if raw_value in definitions:
        return raw_value

    if raw_value.endswith("]") and "[" in raw_value:
        candidate = raw_value.rsplit("[", 1)[1][:-1].strip()
        if candidate in definitions:
            return candidate

    # Current templates mark required columns with a trailing asterisk. It is
    # presentation only and is not part of the configured field label.
    readable_label = raw_value[:-2].rstrip() if raw_value.endswith(" *") else raw_value
    label_matches = [
        key for key, field in definitions.items()
        if readable_label.casefold() == str(field.get("label") or "").strip().casefold()
    ]
    return label_matches[0] if len(label_matches) == 1 else raw_value


def validate_csv_headers(fieldnames, definitions, form):
    """Normalize harmless CSV header characters and report exact mismatches."""
    if not fieldnames:
        raise ValueError("The CSV header row is missing. Download a fresh template and keep its first row.")

    raw_headers = [str(name or "").replace("\ufeff", "").strip() for name in fieldnames]
    blank_columns = [str(position + 1) for position, name in enumerate(raw_headers) if not name]
    if blank_columns:
        raise ValueError(f"CSV header column(s) {', '.join(blank_columns)} are blank. Remove empty columns or download a fresh template.")

    headers = [csv_header_key(name, definitions) for name in raw_headers]
    duplicates = sorted({name for name in headers if headers.count(name) > 1})
    if duplicates:
        raise ValueError(f"Duplicate CSV header(s): {', '.join(duplicates)}. Keep each template column only once.")

    unknown = sorted(set(headers) - set(definitions))
    allowed = ", ".join(
        csv_template_header(csv_import_field(field))
        for field in form["fields"]
        if field.get("visible", True) and field.get("active", True)
        and field["key"] not in {"lead_type", "status"}
    )
    if unknown:
        raise ValueError(
            f"Unsupported CSV header(s) for the selected '{form['name']}' form: {', '.join(unknown)}. "
            f"Allowed headers: {allowed}"
        )

    missing = [
        field["key"] for field in form["fields"]
        if field.get("visible", True) and field.get("active", True) and field["key"] in CSV_REQUIRED_KEYS
        and field["key"] not in {"lead_type", "status"} and field["key"] not in headers
    ]
    if missing:
        raise ValueError(
            f"Missing required CSV header(s): {', '.join(missing)}. Allowed headers: {allowed}"
        )
    return headers


@bp.get("/import-template")
@permission_required("leads", "create")
def import_template():
    import csv
    import io
    from flask import Response
    config = config_for_tenant(current_tenant_id())
    form = csv_import_form(config, request.args.get("form_key"))
    if not form:
        return jsonify({"message": "Choose an enabled lead form before downloading its template"}), 400
    fields = [field for field in form["fields"] if field.get("visible", True) and field.get("active", True) and field["key"] not in {"lead_type", "status"}]
    output = io.StringIO()
    csv.writer(output).writerow([csv_template_header(csv_import_field(field)) for field in fields])
    filename = f"{form['key']}-lead-import-template.csv"
    return Response("\ufeff" + output.getvalue(), mimetype="text/csv", headers={"Content-Disposition": attachment_disposition(filename, "lead-import-template.csv")})


@bp.post("/import")
@permission_required("leads", "create")
def import_leads():
    import csv
    import io
    import json
    from services.lead_customization_service import is_custom_key
    upload = request.files.get("file")
    if not upload:
        return jsonify({"message": "Upload a UTF-8 CSV file"}), 400
    if not str(upload.filename or "").lower().endswith(".csv"):
        return jsonify({"message": "Only .csv files can be imported"}), 415
    config = config_for_tenant(current_tenant_id())
    form = csv_import_form(config, request.form.get("form_key"))
    if not form:
        return jsonify({"message": "Choose the same enabled lead form used to download this CSV template"}), 400
    definitions = {field["key"]: field for field in form["fields"]}
    try:
        csv_stream = io.TextIOWrapper(upload.stream, encoding="utf-8-sig", newline="")
        reader = csv.DictReader(csv_stream)
        reader.fieldnames = validate_csv_headers(reader.fieldnames, definitions, form)
        records = []
        existing_leads = Lead.query.filter(Lead.tenant_id == current_tenant_id()).all()
        leads_by_phone = {}
        leads_by_email = {}
        for existing in existing_leads:
            normalized_phone = normalize_phone(existing.phone)
            normalized_email = normalize_email(existing.email)
            if normalized_phone:
                leads_by_phone.setdefault(normalized_phone, existing)
            if normalized_email:
                leads_by_email.setdefault(normalized_email, existing)
        for line, row in enumerate(reader, 2):
            if None in row:
                raise ValueError(f"Row {line}: too many columns")
            data = {key: value for key, value in row.items() if value not in (None, "")}
            for key, value in list(data.items()):
                field = definitions[key]
                if not is_custom_key(key):
                    continue
                if field["type"] == "checkbox":
                    if value.casefold() not in {"true", "false", "yes", "no", "1", "0"}:
                        raise ValueError(f"Row {line}: {field['label']} requires true/false")
                    data[key] = value.casefold() in {"true", "yes", "1"}
                elif field["type"] in {"select", "multiselect"}:
                    choices = json.loads(value) if field["type"] == "multiselect" and value.startswith("[") else value.split("|") if field["type"] == "multiselect" else [value]
                    if not isinstance(choices, list):
                        raise ValueError(f"Row {line}, column '{field['label']}': enter choices separated by |")
                    mapped = [csv_active_option_key(choice, field["options"], line, field["label"]) for choice in choices]
                    data[key] = mapped if field["type"] == "multiselect" else mapped[0]
            if data.get("source"):
                data["source"] = csv_active_option_key(data["source"], config["sources"], line, "Source")
            data.update(lead_form_key=form["key"], lead_category=form["kind"], status="new", source=data.get("source") or next(choice["key"] for choice in config["sources"] if choice["active"]))
            if not has_permission(current_user(), "leads", "assign"):
                data["assigned_to"] = current_user().id
            try:
                validate_manual_lead(data, config, required_keys=CSV_REQUIRED_KEYS)
                if has_permission(current_user(), "leads", "assign"):
                    data["assigned_to"] = csv_assignee_id(data.get("assigned_to"))
                else:
                    data["assigned_to"] = current_user().id
                lead = normalize_lead(update_model(Lead(tenant_id=current_tenant_id()), data, ALLOWED))
                normalized_phone = normalize_phone(lead.phone)
                normalized_email = normalize_email(lead.email)
                identity_matches = []
                for match in (leads_by_phone.get(normalized_phone), leads_by_email.get(normalized_email)):
                    if match is not None and match not in identity_matches:
                        identity_matches.append(match)
                ensure_unique_lead_identity(lead, identity_matches)
                lead.lead_form_key = form["key"]
                lead.service = lead.service or form["name"]
                apply_custom_values(lead, data)
                for key in ("travel_date", "expected_close_date"):
                    if key in data:
                        setattr(lead, key, parse_date(data[key]))
                if str(lead.notes or "").strip():
                    score_and_apply_lead(lead, allow_external=False)
                else:
                    lead.tag = "warm"
                    lead.ai_score = 50
                    lead.ai_reason = "Warm by default because the CSV import did not include notes."
                    lead.ai_score_factors = "No notes supplied"
                    lead.ai_next_best_action = "Review the lead and capture their requirements."
                    lead.ai_scored_at = datetime.utcnow()
                records.append(lead)
                if normalized_phone:
                    leads_by_phone.setdefault(normalized_phone, lead)
                if normalized_email:
                    leads_by_email.setdefault(normalized_email, lead)
            except (ValueError, TypeError) as exc:
                raise ValueError(f"Row {line}: {exc}") from exc
        if not records:
            raise ValueError("The CSV file contains no records")
    except (ValueError, TypeError, UnicodeDecodeError, csv.Error) as exc:
        return jsonify({"message": str(exc)}), 400
    usage_transaction, usage_error = reserve_record_capacity(len(records), "lead_csv_import")
    if usage_error:
        return usage_error
    db.session.add_all(records)
    log_activity(current_user().id, "leads_imported", "lead", meta=f"{len(records)} records; form {form['key']}")
    commit_usage(usage_transaction, count_usage=False)
    db.session.commit()
    return jsonify({"created": len(records), "message": f"Imported {len(records)} leads in New stage. No external messages were sent."}), 201


def scoped():
    user = current_user()
    q = Lead.query.filter(Lead.tenant_id == current_tenant_id())
    return q if user.role == "admin" else q.filter(Lead.assigned_to == user.id)


def lead_payloads(leads):
    """Serialize leads with assignment data resolved from the tenant's users.

    The foreign key is the source of truth. Resolving the page in one query
    keeps existing, edited, and CSV-imported leads consistent even when an
    ORM relationship or a legacy custom field contains stale owner data.
    """
    rows = list(leads)
    assigned_ids = {lead.assigned_to for lead in rows if lead.assigned_to is not None}
    assigned_names = dict(User.query.with_entities(User.id, User.name).filter(
        User.tenant_id == current_tenant_id(),
        User.id.in_(assigned_ids),
    ).all()) if assigned_ids else {}
    payloads = []
    for lead in rows:
        payload = lead.to_dict()
        payload["assigned_to"] = lead.assigned_to
        payload["assigned_name"] = assigned_names.get(lead.assigned_to)
        payloads.append(payload)
    return payloads


def lead_payload(lead):
    return lead_payloads([lead])[0]


def newest_first(query):
    """Keep lead collections in stable, newest-created-first order."""
    return query.order_by(Lead.created_at.desc(), Lead.id.desc())


def active_leads():
    """Leads still being worked, excluding records already marked won."""
    return scoped().filter(Lead.status != "won")


def multi_value_arg(args, key):
    """Return the distinct non-blank values of a comma-separated filter."""
    values = []
    for raw in args.getlist(key) if hasattr(args, "getlist") else [args.get(key)]:
        for part in str(raw or "").split(","):
            value = part.strip()
            if value and value not in values:
                values.append(value)
    return values


def filtered_leads(args):
    """Apply the same filters to the Leads table and its CSV export."""
    q = scoped()
    segment = args.get("segment")
    if segment == "academic":
        q = q.filter(Lead.lead_category.in_(["course", "internship"]))
    elif segment == "project":
        q = q.filter(Lead.lead_category.in_(["business", "project"]))

    form_key = args.get("form_key")
    if form_key:
        config = config_for_tenant(current_tenant_id())
        form = form_for_key(config, form_key, include_disabled=True)
        if not form:
            raise LookupError("Lead Form not found")
        q = q.filter(
            (Lead.lead_form_key == form_key) |
            (Lead.lead_form_key.is_(None) & (Lead.lead_category == form["kind"]))
        )

    # Dropdown filters accept several comma-separated values ("won,lost"),
    # matched with OR. A single value behaves exactly as before.
    statuses = multi_value_arg(args, "status")
    open_stage = args.get("stage") == "open"
    if open_stage and statuses:
        q = q.filter(Lead.status.in_(list(dict.fromkeys([*status_keys_by_type(current_tenant_id(), "open"), *statuses]))))
    elif open_stage:
        q = q.filter(Lead.status.in_(status_keys_by_type(current_tenant_id(), "open")))
    elif statuses:
        q = q.filter(Lead.status.in_(statuses))
    for key in ("assigned_to", "lead_category"):
        values = multi_value_arg(args, key)
        if values:
            q = q.filter(getattr(Lead, key).in_(values))

    tags = [value for value in multi_value_arg(args, "tag") or multi_value_arg(args, "classification") if value != "all"]
    if tags:
        q = q.filter(Lead.tag.in_(tags))

    # Source options and the Voice AI / Automation system options are one
    # dropdown, so picking from both means "either", not "both".
    source_matches = []
    for source in multi_value_arg(args, "source"):
        if source in {"chatbot", "whatsapp", "instagram", "messenger"}:
            source_matches.append(or_(
                and_(Lead.source_system == "chatbot", Lead.source_channel == source),
                and_(or_(Lead.source_system.is_(None), Lead.source_system != "chatbot"), Lead.source == source),
            ))
        else:
            source_matches.append(Lead.source == source)
    source_systems = multi_value_arg(args, "source_system")
    if source_systems:
        source_matches.append(Lead.source_system.in_(source_systems))
    if source_matches:
        q = q.filter(or_(*source_matches))

    if args.get("city"):
        q = q.filter(Lead.city.ilike(f"%{args['city']}%"))
    if args.get("service"):
        q = q.filter(Lead.service.ilike(f"%{args['service']}%"))
    reason_matches = []
    for raw_reason in multi_value_arg(args, "lost_reason"):
        if raw_reason.lower() == "not specified":
            reason_matches.append((Lead.lost_reason.is_(None)) | (func.trim(Lead.lost_reason) == ""))
        else:
            reason_matches.append(Lead.lost_reason == canonical_lost_reason(raw_reason))
    if reason_matches:
        q = q.filter(or_(*reason_matches))
    if args.get("min_value"):
        q = q.filter(Lead.deal_value >= int(args["min_value"]))
    if args.get("max_value"):
        q = q.filter(Lead.deal_value <= int(args["max_value"]))
    if args.get("expected_from"):
        q = q.filter(Lead.expected_close_date >= parse_date(args["expected_from"]))
    if args.get("expected_to"):
        q = q.filter(Lead.expected_close_date <= parse_date(args["expected_to"]))
    if args.get("created_from"):
        start_date = parse_date(args["created_from"])
        q = q.filter(Lead.created_at >= datetime.combine(start_date, time.min) - IST_OFFSET)
    if args.get("created_to"):
        end_date = parse_date(args["created_to"]) + timedelta(days=1)
        q = q.filter(Lead.created_at < datetime.combine(end_date, time.min) - IST_OFFSET)
    # The quick search is intentionally narrower than the advanced/custom
    # filters. A user's name or phone query must not match email, notes,
    # service, custom fields, or legacy assignment data.
    custom_filter_args = {key: value for key, value in args.items() if key != "search"}
    q = apply_custom_filters(
        q, Lead, config_for_tenant(current_tenant_id()), "leads", custom_filter_args,
    )
    search = str(args.get("search") or "").strip()
    if search:
        matches = [Lead.name.icontains(search, autoescape=True)]
        phone_digits = "".join(character for character in search if character.isdigit())
        # Phones are stored as 9865479090, +919865479090 or 919865479090.
        # "+91 98654 79090" or "09865479090" must still find all of them, so
        # a full number is matched on its last 10 digits (13 Nov 2026).
        if len(phone_digits) > 10:
            phone_digits = phone_digits[-10:]
        if phone_digits:
            phone_value = func.coalesce(Lead.phone, "")
            for character in (" ", "+", "-", "(", ")", ".", "/", "\\"):
                phone_value = func.replace(phone_value, character, "")
            matches.append(phone_value.contains(phone_digits, autoescape=True))
        q = q.filter(or_(*matches))
    return newest_first(q)


def normalize_lead(lead):
    lead.phone = str(lead.phone or "").strip()
    lead.email = str(lead.email or "").strip().casefold() or None
    category = lead.lead_category or "course"
    lead.source = lead.source or "website"
    try:
        lead.deal_value = max(0, int(lead.deal_value or 0))
    except (TypeError, ValueError):
        lead.deal_value = 0
    try:
        lead.probability = max(0, min(100, int(lead.probability or 0)))
    except (TypeError, ValueError):
        lead.probability = 10
    if lead.status == "won":
        lead.probability = 100
        lead.lost_reason = None
        lead.lost_reason_detail = None
    elif is_lost_status(lead.tenant_id, lead.status):
        lead.lost_reason, lead.lost_reason_detail = validate_lost_reason(
            lead.status, lead.lost_reason, lead.lost_reason_detail, tenant_id=lead.tenant_id,
        )
    else:
        lead.lost_reason = None
        lead.lost_reason_detail = None
    if category == "course":
        lead.service = lead.course_name or lead.service or "Course Enquiry"
    elif category == "internship":
        lead.service = lead.internship_name or lead.service or "Internship Enquiry"
    elif category == "business":
        lead.service = lead.business_requirement or lead.service or "Business Enquiry"
        lead.company = lead.business_name or lead.company
    return lead


def apply_lead_input(lead, data):
    # Parse all dates before touching the ORM object. Workflow/consent queries
    # can autoflush immediately, before the endpoint's final commit.
    normalized = dict(data)
    for key in ("expected_close_date", "travel_date"):
        if key in normalized:
            try:
                normalized[key] = parse_date(normalized[key]) if normalized[key] else None
            except (TypeError, ValueError, AttributeError):
                raise ValueError(f"{key.replace('_', ' ').title()} must be a valid date (YYYY-MM-DD)")
    for key in ("marketing_opt_in_at", "opted_out_at"):
        if key in normalized:
            try:
                normalized[key] = parse_datetime(normalized[key]) if normalized[key] else None
            except (TypeError, ValueError, AttributeError):
                raise ValueError(f"{key.replace('_', ' ').title()} must be a valid date and time")
    return normalize_lead(update_model(lead, normalized, ALLOWED))


def normalize_consent(lead, data, actor_id=None):
    now = datetime.utcnow()
    if (lead.marketing_opt_in or lead.whatsapp_opt_in) and not lead.marketing_opt_in_at:
        lead.marketing_opt_in_at = now
        lead.marketing_opt_in_source = lead.marketing_opt_in_source or "crm_manual"
    if data.get("opted_out") is True:
        lead.opted_out_at = lead.opted_out_at or now
        lead.opted_out_reason = lead.opted_out_reason or "Marked Do Not Message in CRM"
        if lead.id:
            cancel_followups(lead, "Lead opted out of WhatsApp communication", actor_id)
        else:
            lead.ai_followup_enabled = False
            lead.ai_next_followup_at = None
            lead.ai_followup_paused_reason = "Lead opted out of WhatsApp communication"
            lead.ai_followup_stop_reason = "Lead opted out of WhatsApp communication"
            lead.ai_followup_stopped_at = now
    elif data.get("opted_out") is False:
        lead.opted_out_at = None
        lead.opted_out_reason = None
    return lead


def message_status(result):
    if result.get("ok"):
        return "sent"
    if result.get("skipped"):
        return "skipped"
    return "failed"


def assignable_staff(assigned_to):
    try:
        user_id = int(assigned_to)
    except (TypeError, ValueError):
        return None
    return User.query.filter(
        User.id == user_id,
        User.tenant_id == current_tenant_id(),
        User.is_active == 1,
        User.role != "admin",
    ).first()


def customer_message(lead):
    if lead.lead_category == "course":
        subject = f"Welcome as a customer - {lead.course_name or lead.service}"
        body = f"Hi {lead.name}, welcome to Digidara Technologies. Your course enquiry for {lead.course_name or lead.service} is confirmed, and our team will share the next steps shortly."
    elif lead.lead_category == "internship":
        subject = f"Internship onboarding - {lead.internship_name or lead.service}"
        duration = f"{lead.program_duration} " if lead.program_duration else ""
        body = f"Hi {lead.name}, welcome to Digidara Technologies. Your {duration}{lead.internship_name or lead.service} internship is confirmed, and our team will guide you through onboarding."
    else:
        subject = "Business customer onboarding - Digidara Technologies"
        body = f"Hi {lead.name}, welcome to Digidara Technologies. We are happy to start working with you on {lead.business_requirement or lead.service}. Our business team will contact you with the next steps."
    return subject, " ".join(body.split())


def send_customer_welcome(customer, lead):
    send_customer_conversion_welcome(customer, lead)


def customer_conversion_data(lead, values=None):
    from services.lead_customization_service import validate_custom_values
    existing = Customer.query.filter_by(tenant_id=lead.tenant_id, lead_id=lead.id).first()
    data = {"custom_fields": values or {}}
    validate_custom_values(data, config_for_tenant(lead.tenant_id), "customers", existing=existing)
    return data


def convert_won_lead_to_customer(lead, values=None):
    if lead.status != "won":
        return None
    custom_data = customer_conversion_data(lead, values)
    customer = Customer.query.filter_by(lead_id=lead.id).first()
    is_new = customer is None
    if not customer:
        customer = Customer(lead_id=lead.id, tenant_id=lead.tenant_id)
        db.session.add(customer)
    customer.name = lead.name
    customer.phone = lead.phone
    customer.email = lead.email
    customer.company = lead.company or lead.business_name
    customer.service = lead.service
    customer.value = lead.deal_value or customer.value or 0
    customer.status = "active"
    customer.assigned_to = lead.assigned_to
    customer.notes = lead.notes
    apply_custom_values(customer, custom_data)
    db.session.flush()
    cancel_followups(lead, "Lead converted to customer", current_user().id)
    if is_new:
        send_customer_welcome(customer, lead)
        log_activity(current_user().id, "lead_converted_to_customer", "customer", customer.id, customer.name)
    return customer


def remove_reopened_lead_customer(lead):
    """Reverse the generated customer record when a Won lead is reopened.

    Communication history is moved back to the lead. Customer-only notes and
    documents are removed because the customer record no longer exists.
    """
    customer = Customer.query.filter_by(tenant_id=lead.tenant_id, lead_id=lead.id).first()
    if not customer:
        return False
    customer_id = customer.id
    customer_name = customer.name
    CampaignRecipient.query.filter_by(tenant_id=lead.tenant_id, customer_id=customer_id).update(
        {CampaignRecipient.customer_id: None, CampaignRecipient.lead_id: lead.id},
        synchronize_session=False,
    )
    CustomerNote.query.filter_by(tenant_id=lead.tenant_id, customer_id=customer_id).delete(synchronize_session=False)
    CustomerDocument.query.filter_by(tenant_id=lead.tenant_id, customer_id=customer_id).delete(synchronize_session=False)
    MessageLog.query.filter_by(
        tenant_id=lead.tenant_id, recipient_type="customer", recipient_id=customer_id,
    ).update({MessageLog.recipient_type: "lead", MessageLog.recipient_id: lead.id}, synchronize_session=False)
    CommunicationSummary.query.filter_by(
        tenant_id=lead.tenant_id, recipient_type="customer", recipient_id=customer_id,
    ).update({CommunicationSummary.recipient_type: "lead", CommunicationSummary.recipient_id: lead.id}, synchronize_session=False)
    db.session.delete(customer)
    db.session.flush()
    log_activity(
        current_user().id,
        "lead_customer_conversion_reversed",
        "lead",
        lead.id,
        customer_name,
        f"Lead moved from won to {lead.status}",
    )
    return True


def score_lead(lead, meter_usage=True):
    return score_and_apply_lead(lead, meter_usage=meter_usage)


def delete_lead_records(rows):
    """Delete leads and owned detail records without violating foreign keys."""
    lead_ids = [lead.id for lead in rows]
    if not lead_ids:
        return 0
    tenant_id = current_tenant_id()
    from models.lead_call import LeadCall
    human_calls = LeadCall.query.filter(LeadCall.tenant_id == tenant_id, LeadCall.lead_id.in_(lead_ids))
    if human_calls.filter(LeadCall.ended_at.is_(None), LeadCall.caller_id != "tely").first():
        abort(409, description="End the active call before deleting this lead.")
    # Retain the call's snapshots; deleting a lead must never delete private recordings silently.
    human_calls.update({LeadCall.lead_id: None}, synchronize_session=False)
    customer_ids = [row.id for row in Customer.query.filter(
        Customer.tenant_id == tenant_id, Customer.lead_id.in_(lead_ids),
    ).all()]
    followup_ids = [row.id for row in AIFollowUpHistory.query.filter(
        AIFollowUpHistory.tenant_id == tenant_id, AIFollowUpHistory.lead_id.in_(lead_ids),
    ).all()]

    CampaignRecipient.query.filter(
        CampaignRecipient.tenant_id == tenant_id, CampaignRecipient.lead_id.in_(lead_ids),
    ).update({CampaignRecipient.lead_id: None}, synchronize_session=False)
    if customer_ids:
        CampaignRecipient.query.filter(
            CampaignRecipient.tenant_id == tenant_id, CampaignRecipient.customer_id.in_(customer_ids),
        ).update({CampaignRecipient.customer_id: None}, synchronize_session=False)
    Student.query.filter(Student.tenant_id == tenant_id, Student.lead_id.in_(lead_ids)).update(
        {Student.lead_id: None}, synchronize_session=False,
    )
    if customer_ids:
        CustomerNote.query.filter(CustomerNote.tenant_id == tenant_id, CustomerNote.customer_id.in_(customer_ids)).delete(synchronize_session=False)
        CustomerDocument.query.filter(CustomerDocument.tenant_id == tenant_id, CustomerDocument.customer_id.in_(customer_ids)).delete(synchronize_session=False)
        MessageLog.query.filter(
            MessageLog.tenant_id == tenant_id,
            MessageLog.recipient_type == "customer",
            MessageLog.recipient_id.in_(customer_ids),
        ).delete(synchronize_session=False)
        CommunicationSummary.query.filter(
            CommunicationSummary.tenant_id == tenant_id,
            CommunicationSummary.recipient_type == "customer",
            CommunicationSummary.recipient_id.in_(customer_ids),
        ).delete(synchronize_session=False)
        Customer.query.filter(Customer.tenant_id == tenant_id, Customer.id.in_(customer_ids)).delete(synchronize_session=False)

    MessageLog.query.filter(
        MessageLog.tenant_id == tenant_id,
        or_(
            (MessageLog.recipient_type == "lead") & MessageLog.recipient_id.in_(lead_ids),
            MessageLog.followup_id.in_(followup_ids) if followup_ids else False,
        ),
    ).delete(synchronize_session=False)
    CommunicationSummary.query.filter(
        CommunicationSummary.tenant_id == tenant_id,
        CommunicationSummary.recipient_type == "lead",
        CommunicationSummary.recipient_id.in_(lead_ids),
    ).delete(synchronize_session=False)
    AIFollowUpPromptLog.query.filter(
        AIFollowUpPromptLog.tenant_id == tenant_id, AIFollowUpPromptLog.lead_id.in_(lead_ids),
    ).delete(synchronize_session=False)
    AIFollowUpHistory.query.filter(
        AIFollowUpHistory.tenant_id == tenant_id, AIFollowUpHistory.lead_id.in_(lead_ids),
    ).delete(synchronize_session=False)
    Lead.query.filter(Lead.tenant_id == tenant_id, Lead.id.in_(lead_ids)).delete(synchronize_session=False)
    return len(lead_ids)


@bp.get("/")
@permission_required("leads", "view")
def list_leads():
    # Won leads remain part of the lead history even after their linked
    # Customer record is created.
    try:
        q = filtered_leads(request.args)
    except LookupError as exc:
        return jsonify({"message": str(exc)}), 404
    except ValueError as exc:
        return jsonify({"message": str(exc)}), 400
    page = max(int(request.args.get("page", 1)), 1)
    per_page = min(max(int(request.args.get("per_page", 20)), 1), 200)
    items = q.paginate(
        page=page,
        per_page=per_page,
        error_out=False,
    )
    return jsonify({"items": lead_payloads(items.items), "total": items.total, "page": page})


@bp.get("/overview")
@permission_required("leads", "view")
def leads_overview():
    try:
        q = filtered_leads(request.args).order_by(None)
    except LookupError as exc:
        return jsonify({"message": str(exc)}), 404
    except ValueError as exc:
        return jsonify({"message": str(exc)}), 400
    category_counts = dict(q.with_entities(Lead.lead_category, func.count(Lead.id)).group_by(Lead.lead_category).all())
    status_counts = dict(q.with_entities(Lead.status, func.count(Lead.id)).group_by(Lead.status).all())
    course = int(category_counts.get("course", 0) or 0)
    internship = int(category_counts.get("internship", 0) or 0)
    project = int(category_counts.get("business", 0) or 0) + int(category_counts.get("project", 0) or 0)
    config = config_for_tenant(current_tenant_id())
    form_counts = {}
    for form in config.get("forms", []):
        form_counts[form["key"]] = q.filter(
            (Lead.lead_form_key == form["key"]) |
            (Lead.lead_form_key.is_(None) & (Lead.lead_category == form["kind"]))
        ).count()
    return jsonify({
        "total": q.count(),
        "course": course,
        "internship": internship,
        "academic": course + internship,
        "project": project,
        "forms": form_counts,
        "statuses": {key: int(value or 0) for key, value in status_counts.items()},
        "hot_open": q.filter(Lead.tag == "hot", Lead.status.in_(status_keys_by_type(current_tenant_id(), "open"))).count(),
    })


@bp.get("/assignees")
@permission_required("leads", "assign")
def assignees():
    rows = User.query.filter(
        User.tenant_id == current_tenant_id(),
        User.is_active == 1,
        User.role != "admin",
    ).order_by(User.name.asc()).all()
    return jsonify([{
        "id": user.id,
        "name": user.name,
        "role": user.role,
        "department": user.department,
    } for user in rows])


@bp.get("/duplicates")
@permission_required("leads", "view")
def duplicates():
    rows = active_leads().all()
    groups = {}
    for lead in rows:
        phone = normalize_phone(lead.phone)
        email = normalize_email(lead.email)
        for key in [f"phone:{phone}" if phone else None, f"email:{email}" if email else None]:
            if key:
                groups.setdefault(key.lower(), []).append(lead)
    result = []
    for key, leads in groups.items():
        if len(leads) > 1:
            result.append({"match": key, "leads": [lead.to_dict() for lead in leads]})
    return jsonify(result)


@bp.get("/export")
@permission_required("campaigns", "export")
@throttle_export
def export_leads():
    from routes.campaigns import lead_export_response
    try:
        query = filtered_leads(request.args)
    except LookupError as exc:
        return jsonify({"message": str(exc)}), 404
    except ValueError as exc:
        return jsonify({"message": str(exc)}), 400
    return lead_export_response({}, "leads.csv", use_customization=True, query=query)


@bp.post("/bulk")
@permission_required("leads", "view")
def bulk_update():
    data = request.get_json() or {}
    ids = data.get("ids") or []
    action = data.get("action")
    if not ids or action not in {"status", "tag", "assign", "delete"}:
        return jsonify({"message": "Valid ids and action are required"}), 400
    if action in {"status", "tag"} and not has_permission(current_user(), "leads", "update"):
        return jsonify({"message": "Lead update permission required"}), 403
    if action == "delete" and not has_permission(current_user(), "leads", "delete"):
        return jsonify({"message": "Lead deletion permission required"}), 403
    assignee = None
    lost_reason = None
    lost_reason_detail = None
    if action == "assign":
        if not has_permission(current_user(), "leads", "assign"):
            return jsonify({"message": "Lead assignment permission required"}), 403
        assignee = assignable_staff(data.get("value"))
        if not assignee:
            return jsonify({"message": "Select an active staff member"}), 400
    if action == "status" and is_lost_status(current_tenant_id(), data.get("value")):
        try:
            lost_reason, lost_reason_detail = validate_lost_reason(
                data.get("value"), data.get("lost_reason"), data.get("lost_reason_detail"), tenant_id=current_tenant_id(),
            )
        except ValueError as exc:
            return jsonify({"message": str(exc)}), 400
    q = scoped().filter(Lead.id.in_(ids))
    rows = q.all()
    if action == "status":
        try:
            for lead in rows:
                validate_manual_lead({"status": data.get("value")}, config_for_tenant(lead.tenant_id), existing=lead)
                if data.get("value") == "won":
                    if not has_permission(current_user(), "leads", "convert"):
                        return jsonify({"message": "Lead conversion permission required"}), 403
                    customer_conversion_data(lead)
        except ValueError as exc:
            return jsonify({"message": str(exc) + ". Edit the lead individually to supply required values."}), 400
    if action == "delete":
        deleted = delete_lead_records(rows)
        log_activity(current_user().id, "leads_bulk_deleted", "lead", None, f"{deleted} leads deleted")
        db.session.commit()
        return jsonify({"updated": deleted, "deleted": deleted})
    for lead in rows:
        if action == "status":
            old_status = lead.status
            lead.status = data.get("value") or lead.status
            if is_lost_status(lead.tenant_id, lead.status):
                lead.lost_reason = lost_reason
                lead.lost_reason_detail = lost_reason_detail
            normalize_lead(lead)
            if is_stop_status(lead.tenant_id, lead.status) and lead.status != "won":
                cancel_followups(lead, f"Lead status stops automation: {lead.status}", current_user().id)
            if old_status == "won" and lead.status != "won":
                remove_reopened_lead_customer(lead)
            else:
                convert_won_lead_to_customer(lead)
        elif action == "tag":
            lead.tag = data.get("value") or lead.tag
        elif action == "assign":
            if lead.assigned_to != assignee.id:
                lead.assigned_to = assignee.id
                send_lead_assignment_notification(lead, assignee)
    bulk_action = "leads_status_updated" if action == "status" else "leads_bulk_updated"
    bulk_detail = f"New status: {data.get('value')}" if action == "status" else None
    log_activity(current_user().id, bulk_action, "lead", None, f"{len(rows)} leads affected", bulk_detail)
    db.session.commit()
    return jsonify({"updated": len(rows)})


@bp.post("/")
@permission_required("leads", "create")
def create_lead():
    data = request.get_json() or {}
    config = config_for_tenant(current_tenant_id())
    data["status"] = str(data.get("status") or "new").strip()
    if data["status"] not in {item["key"] for item in config["statuses"]}:
        return jsonify({"message": "Choose a valid Status"}), 400
    actor = current_user()
    if data["status"] == "won" and not has_permission(actor, "leads", "convert"):
        return jsonify({"message": "Lead conversion permission required"}), 403
    try:
        data["lost_reason"], data["lost_reason_detail"] = validate_lost_reason(
            data.get("status") or "new", data.get("lost_reason"), data.get("lost_reason_detail"), tenant_id=current_tenant_id(),
        )
    except ValueError as exc:
        return jsonify({"message": str(exc)}), 400
    selected_form = None
    if customization_enabled(current_tenant_id()) or data.get("lead_form_key"):
        try:
            selected_form = validate_manual_lead(data, config)
        except ValueError as exc:
            return jsonify({"message": str(exc)}), 400
    else:
        selected_form = form_for_key(config, data.get("lead_form_key"), data.get("lead_category"))
    if selected_form:
        data["lead_category"] = selected_form["kind"]
        if selected_form["kind"] == "generic" and not str(data.get("service") or "").strip():
            data["service"] = selected_form["name"]
    if has_permission(actor, "leads", "assign"):
        assigned_staff = assignable_staff(data.get("assigned_to")) if data.get("assigned_to") else None
        assignment_fields = (selected_form or {}).get("fields", config["form_fields"])
        assignment_field = next((field for field in assignment_fields if field["key"] == "assigned_to"), {})
        assignment_required = not customization_enabled(current_tenant_id()) or bool(assignment_field.get("required"))
        if assignment_required and not assigned_staff:
            return jsonify({"message": "Assigned Staff is required. Select an active staff member."}), 400
        if data.get("assigned_to") and not assigned_staff:
            return jsonify({"message": "Select an active staff member"}), 400
        data["assigned_to"] = assigned_staff.id if assigned_staff else None
    else:
        assigned_staff = actor
        data["assigned_to"] = actor.id
    try:
        lead = apply_lead_input(Lead(tenant_id=current_tenant_id()), data)
    except ValueError as exc:
        return jsonify({"message": str(exc)}), 400
    lead.lead_form_key = selected_form["key"] if selected_form else None
    apply_custom_values(lead, data)
    normalize_consent(lead, data, actor.id)
    if "expected_close_date" in data:
        lead.expected_close_date = parse_date(data["expected_close_date"]) if data.get("expected_close_date") else None
    if "travel_date" in data:
        lead.travel_date = parse_date(data["travel_date"]) if data.get("travel_date") else None
    if "phone" in data or "email" in data:
        try:
            ensure_unique_lead_identity(lead)
        except DuplicateLeadError as exc:
            db.session.rollback()
            return jsonify({"message": str(exc)}), 409
    record_quantity = 2 if data["status"] == "won" else 1
    usage_transaction, usage_error = reserve_record_capacity(record_quantity, "lead_create")
    if usage_error:
        return usage_error
    db.session.add(lead)
    db.session.flush()
    classify_and_apply_lead_type(lead)
    score_and_apply_lead(lead)
    try:
        convert_won_lead_to_customer(lead, data.get("customer_custom_fields"))
    except ValueError as exc:
        db.session.rollback()
        return jsonify({"message": str(exc)}), 400
    if lead.status != "won":
        send_lead_acknowledgement(lead)
    if assigned_staff:
        send_lead_assignment_notification(lead, assigned_staff)
    log_activity(current_user().id, "lead_created", "lead", lead.id, lead.name)
    commit_usage(usage_transaction, count_usage=False)
    db.session.commit()
    return jsonify(lead.to_dict()), 201


@bp.get("/<int:id>")
@permission_required("leads", "view")
def detail(id):
    return jsonify(lead_payload(scoped().filter_by(id=id).first_or_404()))


@bp.get("/<int:id>/timeline")
@permission_required("leads", "view")
def timeline(id):
    lead = scoped().filter_by(id=id).first_or_404()
    messages = MessageLog.query.filter_by(tenant_id=lead.tenant_id, recipient_type="lead", recipient_id=lead.id).order_by(MessageLog.sent_at.desc()).limit(20).all()
    activity = ActivityLog.query.filter_by(tenant_id=lead.tenant_id, entity_type="lead", entity_id=lead.id).order_by(ActivityLog.created_at.desc()).limit(20).all()
    items = [{
        "kind": "lead",
        "title": "Lead created",
        "body": lead.service,
        "timestamp": lead.created_at.isoformat() if lead.created_at else None,
    }]
    items += [{
        "kind": "message",
        "title": f"{m.channel} {m.status}",
        "body": m.message_body,
        "error": m.error_message,
        "timestamp": m.sent_at.isoformat() if m.sent_at else None,
    } for m in messages]
    items += [{"kind": "activity", "title": a.action.replace("_", " ").title(), "body": a.entity_name, "timestamp": a.created_at.isoformat() if a.created_at else None} for a in activity]
    from models.lead_call import LeadCall
    calls = LeadCall.query.filter_by(tenant_id=lead.tenant_id, lead_id=lead.id).order_by(LeadCall.created_at.desc()).limit(50).all()
    items += [{"kind": "call", "title": "Tely call" if c.caller_id == "tely" else "Human call", "timestamp": c.created_at.isoformat(), "call": c.public()} for c in calls]
    return jsonify(sorted(items, key=lambda item: item["timestamp"] or "", reverse=True))


@bp.put("/<int:id>")
@permission_required("leads", "update")
def update(id):
    lead = scoped().filter_by(id=id).first_or_404()
    previous_scoring_signature = lead_scoring_signature(lead)
    data = request.get_json() or {}
    try:
        data["lost_reason"], data["lost_reason_detail"] = validate_lost_reason(
            data.get("status", lead.status),
            data.get("lost_reason", lead.lost_reason),
            data.get("lost_reason_detail", lead.lost_reason_detail), tenant_id=lead.tenant_id,
        )
    except ValueError as exc:
        return jsonify({"message": str(exc)}), 400
    selected_form = None
    if customization_enabled(current_tenant_id()) or data.get("lead_form_key") or lead.lead_form_key:
        try:
            selected_form = validate_manual_lead(data, config_for_tenant(current_tenant_id()), existing=lead)
        except ValueError as exc:
            return jsonify({"message": str(exc)}), 400
    if selected_form:
        data["lead_category"] = selected_form["kind"]
    actor = current_user()
    previous_assignee_id = lead.assigned_to
    new_assignee = None
    if "assigned_to" in data:
        if not has_permission(actor, "leads", "assign"):
            if str(data.get("assigned_to") or "") != str(lead.assigned_to or actor.id):
                return jsonify({"message": "Lead assignment permission required"}), 403
            data["assigned_to"] = lead.assigned_to or actor.id
        else:
            assignee = assignable_staff(data.get("assigned_to")) if data.get("assigned_to") else None
            if data.get("assigned_to") and not assignee:
                return jsonify({"message": "Select an active staff member"}), 400
            data["assigned_to"] = assignee.id if assignee else None
            new_assignee = assignee
    if data.get("status") == "won" and lead.status != "won" and not has_permission(current_user(), "leads", "convert"):
        return jsonify({"message": "Lead conversion permission required"}), 403
    if data.get("status", lead.status) == "won":
        try:
            customer_conversion_data(lead, data.get("customer_custom_fields"))
        except ValueError as exc:
            return jsonify({"message": str(exc)}), 400
    old_status = lead.status
    notes_changed = "notes" in data and str(data.get("notes") or "").strip() != str(lead.notes or "").strip()
    try:
        apply_lead_input(lead, data)
    except ValueError as exc:
        return jsonify({"message": str(exc)}), 400
    if "phone" in data or "email" in data:
        try:
            ensure_unique_lead_identity(lead)
        except DuplicateLeadError as exc:
            db.session.rollback()
            return jsonify({"message": str(exc)}), 409
    if selected_form:
        lead.lead_form_key = selected_form["key"]
    apply_custom_values(lead, data)
    if notes_changed:
        classify_and_apply_lead_type(lead)
    normalize_consent(lead, data, actor.id)
    if is_stop_status(lead.tenant_id, lead.status) and lead.status != "won":
        cancel_followups(lead, f"Lead status stops automation: {lead.status}", current_user().id)
    if new_assignee and previous_assignee_id != lead.assigned_to:
        send_lead_assignment_notification(lead, new_assignee)
    if "expected_close_date" in data:
        lead.expected_close_date = parse_date(data["expected_close_date"]) if data.get("expected_close_date") else None
    if "travel_date" in data:
        lead.travel_date = parse_date(data["travel_date"]) if data.get("travel_date") else None
    rescore_if_changed(lead, previous_scoring_signature)
    conversion_usage = None
    if old_status != "won" and lead.status == "won":
        if not Customer.query.filter_by(tenant_id=lead.tenant_id, lead_id=lead.id).first():
            conversion_usage, usage_error = reserve_record_capacity(1, f"lead_conversion:{lead.id}")
            if usage_error:
                return usage_error
        convert_won_lead_to_customer(lead, data.get("customer_custom_fields"))
    elif lead.status == "won":
        convert_won_lead_to_customer(lead, data.get("customer_custom_fields"))
    elif old_status == "won":
        remove_reopened_lead_customer(lead)
    run_lead_workflows(lead, old_status, lead.status, current_user())
    if old_status != lead.status:
        log_activity(
            current_user().id,
            "lead_status_updated",
            "lead",
            lead.id,
            lead.name,
            f"{old_status} -> {lead.status}",
        )
    else:
        log_activity(current_user().id, "lead_updated", "lead", lead.id, lead.name)
    if conversion_usage is not None:
        commit_usage(conversion_usage, count_usage=False)
    db.session.commit()
    return jsonify(lead.to_dict())


@bp.delete("/<int:id>")
@permission_required("leads", "delete")
def delete(id):
    lead = scoped().filter_by(id=id).first_or_404()
    lead_name = lead.name
    delete_lead_records([lead])
    log_activity(current_user().id, "lead_deleted", "lead", id, lead_name)
    db.session.commit()
    return jsonify({"message": "Lead deleted"})


@bp.post("/<int:id>/classify")
@permission_required("leads", "classify")
@meter_ai("lead_scoring")
def classify(id):
    lead = scoped().filter_by(id=id).first_or_404()
    score_lead(lead, meter_usage=False)
    log_activity(current_user().id, "lead_classified", "lead", lead.id, lead.name)
    db.session.commit()
    return jsonify(lead.to_dict())


@bp.post("/<int:id>/classify-type")
@permission_required("leads", "classify")
@meter_ai("lead_classification")
def classify_type(id):
    lead = scoped().filter_by(id=id).first_or_404()
    classify_and_apply_lead_type(lead, meter_usage=False)
    log_activity(current_user().id, "lead_type_classified", "lead", lead.id, lead.name)
    db.session.commit()
    return jsonify(lead.to_dict())


@bp.post("/score-all")
@permission_required("leads", "classify")
def score_all():
    rows = scoped().filter(Lead.status.in_(status_keys_by_type(current_tenant_id(), "open"))).all()
    usage_transaction = None
    if rows:
        try:
            usage_transaction = reserve_usage(
                current_tenant_id(), "ai_credits", len(rows), "lead_scoring",
                f"lead_score_all:{request.headers.get('Idempotency-Key') or uuid.uuid4().hex}",
                created_by=current_user().id,
            )
        except EntitlementError as exc:
            db.session.rollback()
            return exc.response()
    for lead in rows:
        score_lead(lead, meter_usage=False)
    log_activity(current_user().id, "leads_ai_scored", "lead", None, f"{len(rows)} leads scored")
    if usage_transaction is not None:
        commit_usage(usage_transaction)
    db.session.commit()
    return jsonify({"updated": len(rows)})


@bp.get("/pipeline")
@permission_required("leads", "view")
def pipeline():
    statuses = [item["key"] for item in config_for_tenant(current_tenant_id())["statuses"]]
    query = scoped()
    return jsonify({s: [x.to_dict() for x in newest_first(query.filter_by(status=s)).all()] for s in statuses})
