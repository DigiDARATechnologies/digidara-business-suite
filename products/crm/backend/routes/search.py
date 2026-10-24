from flask import Blueprint, jsonify, request
from sqlalchemy import or_
from urllib.parse import quote_plus

from models import Campaign, Customer, Lead, Student, Task, User, WorkflowRule
from permissions import has_permission
from .utils import current_tenant_id, current_user, permission_required

bp = Blueprint("search", __name__, url_prefix="/api/search")

MIN_QUERY_LENGTH = 2
MAX_RESULTS_PER_MODULE = 5

FEATURES = (
    ("dashboard", "Dashboard", "/dashboard", "business control centre overview summary home"),
    ("leads", "Leads", "/leads", "lead enquiry prospect pipeline opportunity"),
    ("customers", "Customers", "/customers", "customer client account relationship"),
    ("tasks", "Tasks", "/tasks", "task work todo assignment"),
    ("calendar", "Task calendar", "/tasks?display=calendar", "calendar meeting schedule agenda reminder"),
    ("communication", "Communication", "/communication", "communication message email whatsapp send"),
    ("whatsapp_messages", "WhatsApp messages", "/communication/whatsapp", "whatsapp conversation chat message"),
    ("ai_chat", "AI chat", "/ai-chat", "ai assistant copilot chat"),
    ("ai_followups", "AI follow-ups", "/ai-followups", "ai followup follow-up sequence"),
    ("workflows", "Workflows", "/workflows", "workflow automation rule trigger"),
    ("campaigns", "Campaigns", "/campaigns", "campaign outreach broadcast marketing"),
    ("reports", "Reports", "/reports", "report analytics conversion performance"),
    ("employees", "Employees", "/employees", "employee staff team user"),
    ("settings", "Settings", "/settings", "settings configuration integration company profile"),
)


def like_term(term):
    return f"%{term.strip()}%"


def scoped(query, model, owner_field):
    user = current_user()
    query = query.filter(model.tenant_id == current_tenant_id())
    if user.role == "admin":
        return query
    return query.filter(owner_field == user.id)


def result(module, title, subtitle, href, meta=None):
    return {
        "module": module,
        "title": title,
        "subtitle": subtitle,
        "href": href,
        "meta": meta or {},
    }


def search_features(query):
    normalized = query.casefold()
    return [
        result("Feature", label, "Open CRM feature", href, {"feature": permission_key})
        for permission_key, label, href, keywords in FEATURES
        if has_permission(current_user(), permission_key, "view")
        and normalized in f"{label} {keywords}".casefold()
    ]


def search_leads(term):
    if not has_permission(current_user(), "leads", "view"):
        return []
    query = scoped(Lead.query, Lead, Lead.assigned_to)
    query = query.filter(or_(
        Lead.name.ilike(term),
        Lead.phone.ilike(term),
        Lead.email.ilike(term),
        Lead.company.ilike(term),
        Lead.service.ilike(term),
        Lead.city.ilike(term),
    ))
    return [
        result("Leads", lead.name, lead.service or lead.phone, f"/leads?search={quote_plus(lead.name)}", {
            "status": lead.status,
            "tag": lead.tag,
            "id": lead.id,
        })
        for lead in query.order_by(Lead.updated_at.desc()).limit(MAX_RESULTS_PER_MODULE).all()
    ]


def search_customers(term):
    if not has_permission(current_user(), "customers", "view"):
        return []
    query = scoped(Customer.query.filter(Customer.lead_id.isnot(None)), Customer, Customer.assigned_to)
    query = query.filter(or_(
        Customer.name.ilike(term),
        Customer.phone.ilike(term),
        Customer.email.ilike(term),
        Customer.company.ilike(term),
        Customer.service.ilike(term),
    ))
    return [
        result("Customers", customer.name, customer.service or customer.phone, f"/customers?search={quote_plus(customer.name)}", {
            "status": customer.status,
            "value": customer.value,
            "id": customer.id,
        })
        for customer in query.order_by(Customer.updated_at.desc()).limit(MAX_RESULTS_PER_MODULE).all()
    ]


def search_tasks(term):
    if not has_permission(current_user(), "tasks", "view"):
        return []
    query = scoped(Task.query, Task, Task.assigned_to)
    query = query.filter(or_(
        Task.title.ilike(term),
        Task.notes.ilike(term),
        Task.related_name.ilike(term),
    ))
    return [
        result("Tasks", task.title, task.related_name or task.priority, f"/tasks?task={task.id}", {
            "status": task.status,
            "priority": task.priority,
            "id": task.id,
        })
        for task in query.order_by(Task.created_at.desc()).limit(MAX_RESULTS_PER_MODULE).all()
    ]


def search_students(term):
    if not has_permission(current_user(), "education", "view"):
        return []
    query = Student.query.filter(Student.tenant_id == current_tenant_id()).filter(or_(
        Student.name.ilike(term),
        Student.phone.ilike(term),
        Student.email.ilike(term),
    ))
    return [
        result("Students", student.name, (student.course.name if student.course else student.phone), f"/leads?search={student.name}", {
            "status": student.status,
            "id": student.id,
        })
        for student in query.order_by(Student.created_at.desc()).limit(MAX_RESULTS_PER_MODULE).all()
    ]


def search_campaigns(term):
    if not has_permission(current_user(), "campaigns", "view"):
        return []
    query = Campaign.query.filter(Campaign.tenant_id == current_tenant_id()).filter(or_(
        Campaign.name.ilike(term),
        Campaign.audience.ilike(term),
        Campaign.message_body.ilike(term),
    ))
    return [
        result("Campaigns", campaign.name, campaign.status or campaign.channel, "/campaigns", {
            "status": campaign.status,
            "id": campaign.id,
        })
        for campaign in query.order_by(Campaign.updated_at.desc()).limit(MAX_RESULTS_PER_MODULE).all()
    ]


def search_workflows(term):
    if not has_permission(current_user(), "workflows", "view"):
        return []
    query = WorkflowRule.query.filter(WorkflowRule.tenant_id == current_tenant_id()).filter(or_(
        WorkflowRule.name.ilike(term),
        WorkflowRule.description.ilike(term),
        WorkflowRule.entity_type.ilike(term),
        WorkflowRule.trigger_type.ilike(term),
    ))
    return [
        result("Workflows", workflow.name, workflow.description or workflow.trigger_type, "/workflows", {
            "is_active": bool(workflow.is_active),
            "id": workflow.id,
        })
        for workflow in query.order_by(WorkflowRule.updated_at.desc()).limit(MAX_RESULTS_PER_MODULE).all()
    ]


def search_employees(term):
    if not has_permission(current_user(), "employees", "view"):
        return []
    query = User.query.filter(User.tenant_id == current_tenant_id()).filter(or_(
        User.name.ilike(term),
        User.email.ilike(term),
        User.phone.ilike(term),
        User.login_id.ilike(term),
        User.department.ilike(term),
        User.branch.ilike(term),
    ))
    return [
        result("Employees", employee.name, employee.department or employee.email, "/employees", {
            "is_active": bool(employee.is_active),
            "id": employee.id,
        })
        for employee in query.order_by(User.name).limit(MAX_RESULTS_PER_MODULE).all()
    ]


@bp.get("/")
@permission_required("dashboard", "view")
def global_search():
    query = (request.args.get("q") or "").strip()
    if len(query) < MIN_QUERY_LENGTH:
        return jsonify({"query": query, "items": [], "total": 0})

    term = like_term(query)
    items = (
        search_features(query)
        + search_leads(term)
        + search_customers(term)
        + search_tasks(term)
        + search_students(term)
        + search_campaigns(term)
        + search_workflows(term)
        + search_employees(term)
    )
    return jsonify({"query": query, "items": items, "total": len(items)})
