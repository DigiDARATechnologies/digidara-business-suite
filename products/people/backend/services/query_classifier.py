"""Operational vs knowledge query classification.

The AI gateway (UnifiedAIService) answers knowledge questions only: policies,
announcements, documents, HR knowledge base. Operational queries (attendance,
leave, payroll, tasks, employee profile, approvals) belong to the existing
live-data/workflow handlers and must never be intercepted by knowledge
retrieval.

Routing order: attendance, leave, payroll, tasks, employee, approvals,
resignations, then knowledge domains (policy, announcement, document,
knowledge base).

Rules:
1. Strong operational terms (absent, late, check-in, payslip, leave balance,
   pending approval, approve, reject, ...) are operational immediately.
2. Otherwise an operational domain noun (attendance, leave, payroll, ...)
   counts as operational only when the query also contains an action word
   (show, who, how many, my, balance, ...). This keeps knowledge questions
   like "leave policy" / "payroll rules" on the knowledge path.
3. Rule 2 is vetoed when a knowledge noun appears anywhere in the query:
   "employee handbook", "policies on employee attendance", "show the leave
   policy document" are knowledge questions even though they contain
   operational nouns (requirement 5: handbook/documents/policies are knowledge).
"""
import calendar
import logging
import re

logger = logging.getLogger(__name__)

# Operational domains, checked in the required routing order (first match wins).
OPERATIONAL_DOMAIN_PATTERNS = (
    ("company", re.compile(
        r"\bcompany\s+profile\b|\borganization\s+profile\b|\babout\s+(?:the\s+|our\s+)?company\b"
        r"|\bcompany\s+(?:information|details|info)\b"
        r"|\bbranches\b|\blocations?\b|\bworking\s+hours\b"
        r"|\bshift\s+(?:configuration|timings?|hours)\b", re.I)),
    ("holidays", re.compile(r"\bholidays?\b", re.I)),
    ("attendance", re.compile(
        r"\battendance\b|\babsent(?:ee(?:ism)?)?\b|\babsence\b|\bcheck(?:ed|s)?[- ]?ins?\b"
        r"|\bcheck(?:ed|s)?[- ]?outs?\b|\bwfh\b|\bwork(?:ing)? from home\b|\btimesheets?\b"
        r"|\bshifts?\b|\blate(?:ness)?\b|\blatecomers?\b|\babsentees?\b|\bpresent(?:ee|ees)?\b|\bon time\b"
        r"|\bday[- ]?wise\b|\bdaily\b|\b(?:came|arriv(?:e|ed|ing|als)?)\b"
        r"|\bovertimes?\b|\banomal(?:y|ies|ous)\b", re.I)),
    ("leave", re.compile(
        r"\bleaves?\b|\bpto\b|\bvacations?\b|\bsick\b|\btime[- ]?off\b", re.I)),
    ("payroll", re.compile(
        r"\bpayroll\b|\bsalar(?:y|ies)\b|\bpayslips?\b|\bwages?\b|\breimbursements?\b", re.I)),
    ("tasks", re.compile(
        r"\btasks?\b|\btodos?\b|\bdeliverables?\b", re.I)),
    ("employee", re.compile(
        r"\bemployees?\b|\bworkforce\b|\bheadcount\b|\bstaff\b|\bcolleagues?\b"
        r"|\bteam members?\b|\bjoin(?:ed|ers?)?\b|\bnew hires?\b|\bdepartments?\b", re.I)),
    ("approvals", re.compile(
        r"\bapprovals?\b", re.I)),
    ("resignations", re.compile(
        r"\bresignations?\b|\bresigned\b|\bnotice\s+period\b|\bserving\s+notice\b|\brelieved?\b"
        r"|\battrition\b", re.I)),
)

# Terms that mark operational intent on their own (no action word needed).
_STRONG_OPERATIONAL = re.compile(
    r"\b(absent|absence|late|lateness|check[- ]?ins?|check[- ]?outs?|not checked in"
    r"|wfh|working from home|timesheets?|payslips?|reimbursements?|leaves? balance"
    r"|pending approvals?|awaiting (?:my )?approval|approv(?:e|es|ed|ing)"
    r"|reject(?:s|ed|ing)?|checked in|latecomers?|joined|joiners?|new hires?"
    r"|notice\s+period|serving\s+notice|got\s+paid|was\s+paid|were\s+paid|got\s+salary|received\s+salary"
    r"|absentees?|relieved"
    r"|company profile|organization profile|about (?:the |our )?company|company (?:information|details|info)"
    r"|accepted resignations?|completed resignations?|resignations? (?:approved|accepted|completed)"
    # Phase 3A/3B/3C/3D analytics vocabulary: comparative rankings and trend
    # phrasings are data requests on their own ("most absent employees",
    # "least late", "most punctual"); consolidated dashboard/alert phrasings
    # name an operational report without a domain noun ("hr dashboard",
    # "critical issues", "what needs attention today").
    r"|most\s+absent|most\s+late|most\s+punctual|least\s+absent|least\s+late"
    r"|hr\s+dashboard|workforce\s+dashboard|management\s+dashboard"
    r"|organi[sz]ation\s+summary|daily\s+hr\s+report"
    r"|needs?\s+(?:my\s+)?attention|hr\s+alerts?|workforce\s+alerts?|workforce\s+risks?|critical\s+issues?"
    r"|hr\s+summary|workforce\s+summary"
    r"|headcount\s+growth|upcoming\s+(?:leaves?|pto|vacations?|time\s+off)"
    # Capability-gap audit vocabulary: overtime/attrition/exits are operational
    # HR data requests on their own; dashboard aliases ("executive summary",
    # "operational health", "critical actions") and company facts ("branches",
    # "locations", "working hours", "shift configuration") likewise.
    r"|overtimes?|long\s+leaves?|extended\s+leaves?|attrition"
    r"|executive\s+summary|critical\s+(?:issues|actions)|operational\s+health"
    r"|\bbranches\b|\blocations\b|\bexits\b|\bexited\b"
    r"|shift\s+(?:configuration|timings?)|working\s+hours|next\s+(?:company\s+)?holiday)\b", re.I)

# Action words that pair a domain noun with an operational request.
_ACTION_WORDS = re.compile(
    r"\b(show|list|who|whose|anyone|anybody|summar(?:y|ize|ise)|how many|how much"
    r"|count|pending|my|me|balance|balances|details?|status|history|reports?"
    r"|track|mark|assign(?:ed)?|update[ds]?|edit|change[ds]?|view|check|give|tell"
    r"|on leave|register|directory|breakdown|each|find|active|inactive|department|total"
    r"|disbursed?|paid|salary\s+paid|paid\s+salary|employee[\s-]?wise|per\s+employee"
    r"|available|frequent|frequently|highest|ranking|rank"
    r"|top|trends?|analytics|comparisons?|vs\.?|versus|growth|distribution|dashboards?"
    r"|anomal(?:y|ies)|by\s+employee)\b", re.I)

# Temporal phrases make leave/payroll data requests operational even without an
# explicit action verb ("leave today", "payroll for this month", "salary this
# month", "current payroll"). Scoped to those domains only so knowledge
# questions like "leave policy" / "payroll rules" stay on the knowledge path.
_TEMPORAL_ACTION_WORDS = re.compile(r"\b(today|tonight|current(?:ly)?|this|yesterday|tomorrow|last month|this month|last week|this week|monthly|daily|day[- ]?wise)\b"
    r"|" + "|".join(r"\b" + m.lower() + r"\b" for m in calendar.month_name[1:]),
    re.I)

_TEMPORAL_DOMAINS = ("leave", "payroll", "attendance", "resignations")

# Knowledge nouns that veto the domain+action rule when present anywhere in
# the message (requirement 5: policies, announcements, documents, handbook,
# HR rules are knowledge regardless of surrounding operational nouns).
_KNOWLEDGE_NOUNS = re.compile(
    r"\bpolic(?:y|ies)\b|\bannouncements?\b|\bdocuments?\b|\bhandbooks?\b"
    r"|\bmanuals?\b|\bknowledge base\b|\bhr rules?\b", re.I)

# Admins often glue multi-word HR terms together ("who is onleave today",
# "who is serving noticeperiod"). Split the known glued compounds before any
# pattern matching so both classification and the live-data matchers see the
# well-spaced form. Only these exact tokens are touched.
_COMPOUND_SPLITS = {
    "onleave": "on leave",
    "onleaves": "on leaves",
    "noticeperiod": "notice period",
    "servingnotice": "serving notice",
    "leaverequest": "leave request",
    "leaverequests": "leave requests",
}
_COMPOUND_RE = re.compile(r"\b(" + "|".join(_COMPOUND_SPLITS) + r")\b", re.I)


def normalize_compounds(message: str) -> str:
    """Split glued HR compounds ("onleave" -> "on leave"), leaving the rest of
    the message byte-for-byte unchanged."""
    if not isinstance(message, str):
        return message
    return _COMPOUND_RE.sub(lambda match: _COMPOUND_SPLITS[match.group(0).lower()], message)

KNOWLEDGE_DOMAIN_PATTERNS = (
    ("policy", re.compile(
        r"\bpolic(?:y|ies)\b|\brules?\b|\bguidelines?\b|\bregulations?\b", re.I)),
    ("announcement", re.compile(
        r"\bannouncements?\b|\bnews\b|\bupdates\b|\bnotices?\b|\bcirculars?\b", re.I)),
    ("document", re.compile(
        r"\bdocuments?\b|\bhandbooks?\b|\bmanuals?\b|\bforms?\b", re.I)),
    ("knowledge", re.compile(
        r"\bhr knowledge base\b|\bknowledge base\b|\bwiki\b", re.I)),
)


def classify_query(message: str):
    """Return (is_operational, domain) for a user query.

    Routing order: attendance, leave, payroll, tasks, employee, approvals,
    then knowledge domains (policy, announcement, document, knowledge base).
    Queries matching no pattern are knowledge candidates (the gateway's own
    confidence gating still applies downstream).
    """
    result = _classify_query(message)
    return result


def _classify_query(message: str):
    if not isinstance(message, str) or not message.strip():
        return (False, None)
    message = normalize_compounds(message)
    # How-to questions ("How do I edit an employee?") are workflow-guidance
    # requests, not live-data requests: historically route_live_data never
    # matched them and route_workflow_guidance answered. Vetoed before the
    # operational rules; "how many/much" data queries are unaffected.
    if re.search(r"\bhow\s+(?:do|to|can|should)\b", message, re.I):
        return (False, "workflow_guidance")
    # Personal worked-time questions are attendance data, while general
    # "working hours" questions remain company shift-configuration requests.
    if re.search(
        r"\bmy\s+(?:total\s+)?(?:working|worked|work)\s+(?:hours?|time)\b"
        r"|\bhow\s+(?:many|much)\s+hours?\s+(?:did|have)\s+i\s+work(?:ed)?\b"
        r"|\b(?:total\s+)?hours?\s+i\s+(?:worked|have worked)\b",
        message,
        re.I,
    ):
        return (True, "attendance")
    strong = _STRONG_OPERATIONAL.search(message) is not None
    if strong:
        for domain, pattern in OPERATIONAL_DOMAIN_PATTERNS:
            if pattern.search(message):
                return (True, domain)
        return (True, "operational")
    # Any knowledge noun in the message keeps it on the knowledge path:
    # "employee handbook", "policies on employee attendance", etc.
    if _KNOWLEDGE_NOUNS.search(message):
        for domain, pattern in KNOWLEDGE_DOMAIN_PATTERNS:
            if pattern.search(message):
                return (False, domain)
        return (False, "knowledge")
    for domain, pattern in OPERATIONAL_DOMAIN_PATTERNS:
        for match in pattern.finditer(message):
            window = message[match.end():match.end() + 48]
            if _KNOWLEDGE_NOUNS.search(window):
                continue  # "leave policy", "attendance policies" -> knowledge
            if _ACTION_WORDS.search(message):
                return (True, domain)
            # P1: temporal phrases imply a data request for leave/payroll
            # ("leave today", "payroll for this month", "current payroll").
            if domain in _TEMPORAL_DOMAINS and _TEMPORAL_ACTION_WORDS.search(message):
                return (True, domain)
    for domain, pattern in KNOWLEDGE_DOMAIN_PATTERNS:
        if pattern.search(message):
            return (False, domain)
    return (False, None)


def is_operational_query(message: str) -> bool:
    """True when the query must be served by operational handlers, not RAG."""
    return classify_query(message)[0]


def is_knowledge_query(message: str) -> bool:
    """True when the query is safe to route to the knowledge gateway."""
    return not is_operational_query(message)
