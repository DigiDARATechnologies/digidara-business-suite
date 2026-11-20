"""
LIVE PRODUCTION CODE despite the folder name -- do not treat as dead just
because it sits under app/livekit_agent/ (that call path was retired; this
file was never moved out). search()/get_fast_context() are imported
directly by app/api/openai_realtime.py and called on every turn of the
active Plivo + OpenAI Realtime call path. See app/livekit_agent/__init__.py.

In-memory BM25 knowledge base — replaces ChromaDB for the real-time call path.
Language-specific approved documents with millisecond local retrieval.
Pure Python stdlib, zero network calls and zero vector-database dependency.
"""

import json
import math
import os
import re
import string
from typing import Any, Dict, List, Optional, Tuple

from app.services.knowledge_base import ALL_SEED_DOCS
from app.services.knowledge_base_ta import ALL_SEED_DOCS_TA

# `tenants.id=1` is seeded as a fixed row (see app/database/db.py
# init_db()) and is always DigiDARA's own workspace — never a customer's.
DIGIDARA_TENANT_ID = 1


class Document:
    __slots__ = ("id", "text", "collection", "metadata")
    def __init__(self, id, text, collection, metadata):
        self.id, self.text, self.collection, self.metadata = id, text, collection, metadata


_CORPUS_CACHE: Dict[Tuple[Optional[int], str], List[Document]] = {}


def _tokenize(text: str) -> List[str]:
    text = text.lower()
    text = text.translate(str.maketrans("", "", string.punctuation))
    return [t for t in text.split() if len(t) > 1]


def _normalize_lang(lang: str = "en") -> str:
    normalized = (lang or "en").strip().lower()
    if normalized in {"ta", "ta-in", "tamil"}:
        return "ta"
    return "en"


_TA_QUERY_EXPANSIONS = {
    "fee": "கட்டணம் விலை fees pricing",
    "fees": "கட்டணம் விலை fees pricing",
    "cost": "கட்டணம் விலை fees pricing",
    "price": "கட்டணம் விலை fees pricing",
    "evlo": "எவ்வளவு கட்டணம் விலை fees",
    "evalo": "எவ்வளவு கட்டணம் விலை fees",
    "evolo": "எவ்வளவு கட்டணம் விலை fees",
    "evvalavu": "எவ்வளவு கட்டணம் விலை fees",
    "kaasu": "காசு கட்டணம் விலை fees",
    "amount": "கட்டணம் விலை fees amount",
    "duration": "காலம் duration எத்தனை மாதம்",
    "months": "மாதம் duration காலம்",
    "naal": "நாள் duration காலம்",
    "maasam": "மாதம் duration காலம்",
    "placement": "வேலைவாய்ப்பு career placement resume linkedin interview",
    "job": "வேலைவாய்ப்பு career placement",
    "velai": "வேலை வேலைவாய்ப்பு career placement",
    "irukka": "இருக்கா உள்ளது இருக்கிறது",
    "iruku": "இருக்கு உள்ளது இருக்கிறது",
    "enga": "எங்கே முகவரி location address திருச்சி",
    "where": "எங்கே முகவரி location address",
    "office": "முகவரி location address office",
    "contact": "தொடர்பு தொலைபேசி whatsapp email",
    "phone": "தொலைபேசி contact",
    "whatsapp": "வாட்ஸ்அப் whatsapp தொடர்பு",
    "email": "email மெயில் contact support",
    "மேல் ஐடி": "email மெயில் contact support",
    "ஈமெயில்": "email மெயில் contact support",
    "இமெயில்": "email மெயில் contact support",
    "course": "கோர்ஸ் பயிற்சி training course",
    "courses": "கோர்ஸ் பயிற்சி training course",
    "details": "விவரம் டீடெயில்ஸ் details",
    "detail": "விவரம் டீடெயில்ஸ் details",
    "syllabus": "பாடத்திட்டம் syllabus topics modules",
    "internship": "இன்டர்ன்ஷிப் internship project",
    "certificate": "சான்றிதழ் certificate certification",
    "demo": "டெமோ demo book enroll register",
    "join": "சேர்வது சேர enroll register join",
    "seranum": "சேரணும் சேர்வது enroll register join",
    "enrol": "enrollment application form join register",
    "enroll": "enrollment application form join register",
    "என்ரோல்": "enrollment application form join register",
    "batch": "batch வகுப்பு timing date",
    "timing": "timing நேரம் batch date",
    "online": "online இணையவழி mode",
    "offline": "offline நேரடி வகுப்பு திருச்சி mode",
    "weekend": "weekend சனி ஞாயிறு batch timing",
    "beginner": "beginner basics foundation prior experience suitable ஆரம்பநிலை",
    "fresher": "beginner basics foundation prior experience suitable ஆரம்பநிலை",
    "basic": "beginner basics foundation prior experience suitable ஆரம்பநிலை",
    "experience": "prior experience beginner eligibility basics",
    "chatbot": "chatbot whatsapp website virtual assistant customer support lead capture",
    "agent": "AI agent LangChain LangGraph RAG automation",
    "services": "business services consulting chatbot agent digital marketing",
    "service": "business services consulting chatbot agent digital marketing",
    "product": "products AI CRM Lead Flux AI Academy Career Mate College GPT automation",
    "lead flux": "Lead Flux product lead tracking high intent conversion",
    "leadflux": "Lead Flux product lead tracking high intent conversion",
    "founder": "founder Senthil Rajamarthandan நிறுவனர்",
    "iso": "ISO certification quality information security service management",
    # Tamil-script forms of the same concepts above. Real calls run through
    # Tamil speech-to-text, which transliterates loanwords into Tamil script
    # ("கோர்ஸ்", not "course") -- the English-spelled keys above never match
    # that, so the query never picks up the English terms (course, syllabus,
    # office, timing, ...) that the KB documents themselves are written
    # with, and BM25 finds nothing at all. Keyed on the bare stem so it
    # substring-matches every suffixed/colloquial form (கோர்ஸ்கள், கோர்ஸ்லாம்,
    # கோர்ஸை, ...).
    "கோர்ஸ்": "course courses training program கோர்ஸ் பயிற்சி",
    "இன்டர்ன்ஷிப்": "internship project இன்டர்ன்ஷிப்",
    "இண்டர்ன்ஷிப்": "internship project இன்டர்ன்ஷிப்",
    "சில்லபஸ்": "syllabus topics modules பாடத்திட்டம்",
    "சிலபஸ்": "syllabus topics modules பாடத்திட்டம்",
    "ஆபிஸ்": "office location address முகவரி",
    "டைமிங்": "timing hours business hours batch date நேரம்",
    "வொர்க்கிங்": "working hours business hours timing நேரம்",
}


# Query-expansion entries that name DigiDARA's own brand, products, people or
# city. They are written for DigiDARA's own knowledge base, so they only ever
# apply to DigiDARA's workspace (or unscoped legacy callers) -- never to
# another tenant's queries. Everything else in `_TA_QUERY_EXPANSIONS` is
# general Tamil/Tanglish vocabulary (fees, contact, timing, ...) that any
# business's callers use.
_DIGIDARA_ONLY_TA_KEYS = frozenset({
    "enga", "chatbot", "agent", "services", "service", "product",
    "lead flux", "leadflux", "founder", "iso",
})
_DIGIDARA_TA_EXPANSIONS = {
    key: value for key, value in _TA_QUERY_EXPANSIONS.items()
    if key in _DIGIDARA_ONLY_TA_KEYS
}
# Real calls run through Tamil speech-to-text, which writes "digital
# marketing" as "டிஜிட்டலா ... மார்க்கெட்டிங்" -- the Latin-script KB text never
# matches that (call 202, 2026-09-21).
_DIGIDARA_TA_EXPANSIONS.update({
    "டிஜிட்டல": "digital marketing",
    "மார்க்கெட்டிங்": "digital marketing marketing",
})
_GENERAL_TA_EXPANSIONS = {
    key: value for key, value in _TA_QUERY_EXPANSIONS.items()
    if key not in _DIGIDARA_ONLY_TA_KEYS
}
# "offer" / "என்ன offer பண்ணறாங்க" means "what do you offer", but as a plain
# keyword it matched the contact text ("...WhatsApp share offer பண்ணவும்")
# instead of the business's services (call 202).
# Tamil speech-to-text writes English words in Tamil script ("ஆபீஸ் அட்ரஸ்"),
# which never matched an English knowledge base. Call 300 (8 Oct 2026): the
# office address was in 13 chunks and Agentic AI in 80, yet "ஆபீஸ் அட்ரஸ்"
# and "ஏஜென்டிக் கோர்ஸ் மாடுல்ஸ்" found website boilerplate instead, so the
# agent said it had no address/modules. Keys are matched as substrings.
_ADDRESS_TERMS = "address office location floor tower near bus stand branch visit முகவரி"
_MODULE_TERMS = "modules syllabus topics curriculum week covers learn tools projects"
_GENERAL_TA_EXPANSIONS.update({
    "அட்ரஸ்": _ADDRESS_TERMS, "அட்ரெஸ்": _ADDRESS_TERMS, "முகவரி": _ADDRESS_TERMS,
    "ஆபீஸ்": _ADDRESS_TERMS, "ஆஃபீஸ்": _ADDRESS_TERMS, "ஆபிஸ்": _ADDRESS_TERMS, "office": _ADDRESS_TERMS,
    "லொகேஷன்": _ADDRESS_TERMS, "லோகேஷன்": _ADDRESS_TERMS, "எங்க இருக்கீங்க": _ADDRESS_TERMS,
    "விசிட்": _ADDRESS_TERMS, "பிராஞ்ச்": _ADDRESS_TERMS, "ப்ராஞ்ச்": _ADDRESS_TERMS,
    "மாடுல்": _MODULE_TERMS, "மாட்யூல்": _MODULE_TERMS, "மாடியூல்": _MODULE_TERMS, "மாடுயூல்": _MODULE_TERMS,
    "module": _MODULE_TERMS, "சிலபஸ்": _MODULE_TERMS, "சில்லபஸ்": _MODULE_TERMS, "சிலேபஸ்": _MODULE_TERMS,
    "டாபிக்": _MODULE_TERMS, "டாப்பிக்": _MODULE_TERMS, "கவர் பண்ண": _MODULE_TERMS, "கவர்ப்பண்ண": _MODULE_TERMS,
    "என்ன கத்துக்": _MODULE_TERMS, "கற்றுக்": _MODULE_TERMS,
    "ஏஜென்டிக்": "agentic ai agents langgraph langchain autogen crewai", "ஏஜன்டிக்": "agentic ai agents langgraph langchain autogen crewai",
    "ஜெனரேட்டிவ்": "generative ai genai llm", "ஜென் ஏஐ": "generative ai genai llm",
    "மெஷின் லேர்னிங்": "machine learning ml", "எம்எல்": "machine learning ml",
    # Call 319 (9 Oct 2026): "மிஷின் லெர்னிங்" / "மஷின்" found nothing, so the
    # agent said it would not "guess" the course details it had.
    "மிஷின்": "machine learning ml artificial intelligence professional program course", "மஷின்": "machine learning ml artificial intelligence professional program course", "மெஷின்": "machine learning ml artificial intelligence professional program course", "லெர்னிங்": "machine learning ml artificial intelligence professional program course", "லேர்னிங்": "machine learning ml artificial intelligence professional program course",
    # 9 Oct 2026: "Prompt Engineering-ல என்ன சொல்லித் தருவீங்க" found no syllabus.
    "ப்ராம்ட்": "prompt engineering course syllabus topics", "பிராம்ட்": "prompt engineering course syllabus topics", "ப்ராம்ப்ட்": "prompt engineering course syllabus topics", "பிராம்ப்ட்": "prompt engineering course syllabus topics", "prompt": "prompt engineering course syllabus topics",
    "பைத்தான்": "python programming course syllabus topics", "பைதான்": "python programming course syllabus topics", "பய்தான்": "python programming course syllabus topics", "python": "python programming course syllabus topics",
    "டிஜிட்டல் மார்க்கெட்டிங்": "digital marketing course syllabus topics", "டிஜிட்டல் மார்கெட்டிங்": "digital marketing course syllabus topics", "மார்க்கெட்டிங்": "digital marketing course syllabus topics",
    "சொல்லித் தர": "syllabus topics modules", "சொல்லித்தர": "syllabus topics modules",
    "என்ன என்ன படிக்க": "syllabus topics modules", "என்ன படிப்பீங்க": "syllabus topics modules",
    "வாரம்": "duration weeks hours overview course", "எத்தனை மாசம்": "duration weeks hours overview course", "எத்தனை மாதம்": "duration weeks hours overview course", "எவ்வளவு நாள்": "duration weeks hours overview course",
    "linkedin": "linkedin mastery workshop course", "லிங்க்டின்": "linkedin mastery workshop course", "லிங்க்ட்இன்": "linkedin mastery workshop course", "லிங்கிடின்": "linkedin mastery workshop course",
    "internship": "internship internships 1 month intensive", "இன்டர்ன்ஷிப்": "internship internships 1 month intensive", "இன்டென்சிப்": "internship internships 1 month intensive", "இண்டர்ன்ஷிப்": "internship internships 1 month intensive",
    "founder": "founder managing director md experience years",
    "பவுண்டர்": "founder managing director md experience years",
    "ஃபவுண்டர்": "founder managing director md experience years",
    "நிறுவனர்": "founder managing director md experience years",
    "company name": "org company private limited technologies about",
    "கம்பெனி": "org company private limited technologies about",
    "கம்பணி": "org company private limited technologies about",
    "கம்பனி": "org company private limited technologies about",
    "டேட்டா சயின்ஸ்": "data science", "டேட்டா சைன்ஸ்": "data science", "டேட்டா சாயின்ஸ்": "data science",
    "டேட்டா அனலிட்டிக்ஸ்": "data analytics", "டேட்டா அனலிடிக்ஸ்": "data analytics",
    "ஃபுல் ஸ்டாக்": "full stack", "புல் ஸ்டாக்": "full stack", "ஃபுல்ஸ்டாக்": "full stack",
    "ஃபீஸ்": "fees fee price cost pricing கட்டணம்", "பீஸ்": "fees fee price cost pricing கட்டணம்",
    "டியூரேஷன்": "duration months weeks காலம்", "டூரேஷன்": "duration months weeks காலம்",
    "பேட்ச்": "batch timing schedule date", "டைமிங்": "timing batch schedule",
    "சர்டிபிகேட்": "certificate certification", "சான்றிதழ்": "certificate certification",
    "பிளேஸ்மென்ட்": "placement career job interview", "ப்ளேஸ்மென்ட்": "placement career job interview",
    "இன்டர்ன்ஷிப்": "internship", "இன்டென்சிப்": "internship", "இண்டர்ன்ஷிப்": "internship",
    "ப்ராஜெக்ட்": "project projects consulting", "பிராஜெக்ட்": "project projects consulting",
    "கான்டாக்ட்": "contact phone number email whatsapp", "நம்பர்": "contact phone number whatsapp",
    "ஆன்லைன்": "online mode hybrid", "ஆஃப்லைன்": "offline mode classroom hybrid",
    "பிஸ்னஸ்": "business services consulting", "பிசினஸ்": "business services consulting",
    "offer": "offer offers சலுகை services products plans details",
    "offers": "offer offers சலுகை services products plans details",
    "ஆஃபர்": "offer offers சலுகை services products plans details",
    "ஆபர்": "offer offers சலுகை services products plans details",
    "சலுகை": "offer offers சலுகை services products plans details",
})


def _is_digidara(tenant_id: Optional[int]) -> bool:
    """DigiDARA's own workspace, or a legacy caller that passes no tenant."""
    return tenant_id is None or tenant_id == DIGIDARA_TENANT_ID


_SYNONYM_CACHE: Dict[int, List[Tuple[str, str, str]]] = {}


def _tenant_synonyms(tenant_id: Optional[int], db: Any) -> List[Tuple[str, str, str]]:
    """One tenant's own synonym rules as (lang, term, expansion), cached.

    Tenants edit these in their knowledge base ("ஆஃபர்" -> "discount package").
    Cached per tenant and rebuilt after `invalidate_tenant_index`. A database
    without the table yet (older deployment) simply has no synonyms.
    """
    if tenant_id is None or db is None:
        return []
    if tenant_id in _SYNONYM_CACHE:
        return _SYNONYM_CACHE[tenant_id]
    rules: List[Tuple[str, str, str]] = []
    try:
        cursor = db.cursor()
        cursor.execute(
            "SELECT lang, term, expansion FROM tenant_synonyms WHERE tenant_id=%s",
            (tenant_id,),
        )
        for row in cursor.fetchall():
            term = str(row["term"] or "").strip().lower()
            expansion = str(row["expansion"] or "").strip()
            if term and expansion:
                rules.append((str(row["lang"] or "").strip().lower(), term, expansion))
    except Exception as exc:
        print(f"[InMemoryKB] tenant {tenant_id} synonyms unavailable: {exc}")
    _SYNONYM_CACHE[tenant_id] = rules
    return rules

# English loanwords the Tamil-tuned speech-to-text writes in Tamil script even
# on an English-language call: call 227 (2026-10-01) saved "how can I contact
# them?" as "ஹௌ கேன் ஐ கண்டாக்ட் அவர்கள்?", nothing matched, and the assistant
# said it had no contact details. Applies to every tenant's English search.
_EN_TRANSLITERATION_EXPANSIONS = {
    "கண்டாக்ட்": "contact",
    "காண்டாக்ட்": "contact",
    "கான்டாக்ட்": "contact",
    "நம்பர்": "number phone",
    "போன்": "phone number",
    "சப்போர்ட்": "support",
    "மெயில்": "mail email",
    "ஈமெயில்": "email",
    "இமெயில்": "email",
    "வெப்சைட்": "website",
    "அட்ரஸ்": "address",
    "கோர்ஸ்": "course courses",
    "கோர்சஸ்": "courses",
    "ஃபீஸ்": "fees fee",
    "பீஸ்": "fees fee",
    "சிலபஸ்": "syllabus topics",
    "சில்லபஸ்": "syllabus topics",
    "டாபிக்ஸ்": "topics syllabus",
    "இன்டர்ன்ஷிப்": "internship",
    "இண்டர்ன்ஷிப்": "internship",
    "பிளேஸ்மென்ட்": "placement",
    "சர்டிபிகேட்": "certificate",
    "ட்யூரேஷன்": "duration",
}

# Callers' words for the same need, mapped to the words the knowledge base
# uses. Call 228 (2026-10-01): "what modules are covered in the AI and ML
# program?" got "modules aren't listed" (the course doc says "Topics:"), and
# "how can I enroll it?" missed the enrollment docs.
_EN_SYNONYM_EXPANSIONS = (
    (re.compile(r"\b(modules?|syllabus|curriculum|subjects|chapters|units)\b", re.IGNORECASE),
     "topics syllabus covers"),
    (re.compile(r"\b(enrol\w*|enroll\w*|admissions?|register\w*|registration|"
                r"sign ?up|apply|application|join|joining)\b", re.IGNORECASE),
     "enroll enrolling enrollment register registration join"),
)


def _expand_query(
    query: str, lang: str = "en", tenant_id: Optional[int] = None, db: Any = None,
) -> str:
    lang_key = _normalize_lang(lang)
    lowered = (query or "").lower()
    extra = []
    if lang_key == "ta":
        tables = [_GENERAL_TA_EXPANSIONS]
        if _is_digidara(tenant_id):
            tables.append(_DIGIDARA_TA_EXPANSIONS)
        for table in tables:
            for key, expansion in table.items():
                if key in lowered:
                    extra.append(expansion)
    else:
        for key, expansion in _EN_TRANSLITERATION_EXPANSIONS.items():
            if key in lowered:
                extra.append(expansion)
        for pattern, expansion in _EN_SYNONYM_EXPANSIONS:
            if pattern.search(query or ""):
                extra.append(expansion)
    for rule_lang, term, expansion in _tenant_synonyms(tenant_id, db):
        if rule_lang in ("", "any", lang_key) and term in lowered:
            extra.append(expansion)
    if lang_key != "ta" and not extra:
        return query
    return f"{query} {' '.join(extra)}".strip()


_COURSE_TOPIC_HINTS = {
    # Checked first: callers shorten "AI Systems Engineer" to "AI Engineer"
    # (real call 226), which must not fall through to a generic match.
    "ai systems engineer": "ai_systems_engineer",
    "ai system engineer": "ai_systems_engineer",
    "systems engineer": "ai_systems_engineer",
    "system engineer": "ai_systems_engineer",
    "ai engineer": "ai_systems_engineer",
    "digital marketing": "digital_marketing",
    "genai": "genai_agentic",
    "agentic": "genai_agentic",
    "generative": "genai_agentic",
    "data science": "data_science",
    "machine learning": "ai_ml",
    "ai ml": "ai_ml",
    "ai and ml": "ai_ml",
    "ai & ml": "ai_ml",
    "ai/ml": "ai_ml",
    "python full stack": "python_fullstack",
    "full stack": "python_fullstack",
    "ai for managers": "ai_managers",
    "ai managers": "ai_managers",
    "business leaders": "ai_managers",
}

_COURSE_LIST_QUESTION_RE = re.compile(
    r"\b(courses|programs|programmes|trainings)\b"
    r"|\bwhat\b.*\b(course|program|training)s?\b.*\b(offer|have|available|provide)\b"
    r"|\b(which|what|available)\b.*\b(course|program)\b",
    re.IGNORECASE,
)
# A question about one aspect of the courses wants that aspect's doc instead.
_OTHER_COURSE_INTENT_RE = re.compile(
    r"\b(fees?|cost|price|pricing|contact|duration|syllabus|topics|placement|"
    r"internships?|certificate|certification|enrol\w*|register\w*|batch|timing)\b",
    re.IGNORECASE,
)
# Wording that asks about several courses, even when one is named.
_MANY_COURSES_RE = re.compile(
    r"\b(courses|programs|programmes|other|others|list|all|apart from|besides|except)\b",
    re.IGNORECASE,
)
_TA_COURSE_LIST_QUESTION_RE = re.compile(
    r"(என்னென்ன|எந்தெந்த|எந்த|வேற|வேறு|மற்ற|எல்லா|other|all|list|which|what)"
    r".*(கோர்ஸ்|course|பயிற்சி|program)"
    r"|(கோர்ஸ்கள்|courses|programs)",
    re.IGNORECASE,
)
_COURSE_LIST_DOC_IDS = frozenset({
    "faq_which_courses", "courses_overview", "uploaded_courses_summary",
})


def _course_topic_hint(query: str) -> Optional[str]:
    """A specific course name mentioned anywhere in the query (loanwords
    like "Digital Marketing" survive Tamil ASR in Latin script -- see
    _TA_QUERY_EXPANSIONS's own docstring) -- so a "syllabus" question in a
    multi-course conversation can be pinned to the ONE course's doc
    instead of just the whole courses collection, where a generic doc
    (business masterclass, registration links, ...) can still outscore
    the specific one on raw term overlap alone.
    """
    lowered = (query or "").lower()
    for hint, topic in _COURSE_TOPIC_HINTS.items():
        if hint in lowered:
            return topic
    return None


def _preferred_collections(query: str, lang: str = "en") -> List[str]:
    if _normalize_lang(lang) != "ta":
        return []
    lowered = (query or "").lower()
    # knowledge_query_for_turn folds the assistant's prior turn in as
    # "(Assistant had just said: ...)" at the end of the query -- decisive,
    # exclusionary overrides below must only look at what the CALLER just
    # asked, not at that appended context. Otherwise a caller asking about
    # something else entirely (enrollment, say) right after the assistant
    # happened to mention "syllabus" would get hard-filtered to the
    # courses collection and the real enrollment-steps doc excluded
    # outright -- a real regression this caused on a live call.
    current_turn = lowered.split("(assistant had just said:", 1)[0]
    # "syllabus" is a decisive, unambiguous signal: the caller wants course
    # topic content specifically, full stop -- even in a turn that also
    # carries "fees"/"internship"/etc. from a menu the assistant just
    # offered. Without this override, those broader words each add their
    # own collection preference too, and the flat +3.0 boost every
    # preferred collection gets stops discriminating between them, so the
    # actual course-topic doc can still lose to pricing/internship-overview
    # docs. Short-circuit past the broader multi-collection scoring below.
    if any(word in current_turn for word in [
        "syllabus", "module", "curriculum", "சில்லபஸ்", "சிலபஸ்", "பாடத்திட்டம்", "மாட்யூல்",
    ]):
        return ["courses"]
    # Call 229: the assistant's own menu ("fees, duration, syllabus,
    # enrollment") in the appended context pulled a course-list question to
    # the fees doc. Use what the caller said; fall back to the context only
    # when the caller's words name no collection at all.
    for text in (current_turn, lowered):
        preferences = []
        if any(word in text for word in ["internship", "இன்டர்ன", "இண்டர்ன"]):
            preferences.append("internships")
        if any(word in text for word in ["placement", "job", "career", "வேலை", "வேலைவாய்ப்பு"]):
            preferences.append("career")
        if any(word in text for word in [
            "fee", "fees", "cost", "price", "amount", "evlo", "evalo", "evolo",
            "evvalavu", "kaasu", "கட்டணம்", "விலை", "காசு", "எவ்வளவு",
        ]):
            preferences.append("pricing")
        if any(word in text for word in [
            "contact", "phone", "whatsapp", "office", "enga", "where", "email",
            "முகவரி", "தொடர்பு", "ஆபிஸ்", "டைமிங்", "வொர்க்கிங்",
            "மேல் ஐடி", "ஈமெயில்", "இமெயில்",
        ]):
            preferences.append("contact")
        if any(word in text for word in [
            "enroll", "enrol", "register", "application", "admission", "join", "apply",
            "அட்மிஷன்", "ஜாயின்",
            "சேர", "சேர்வது", "சேரணும்", "என்ரோல்", "ரெஜிஸ்டர்",
        ]):
            preferences.append("enrollment")
        if any(word in text for word in [
            "course", "courses", "duration", "syllabus", "batch", "timing",
            "online", "offline", "maasam", "naal", "beginner", "fresher",
            "basic", "கோர்ஸ்", "பயிற்சி", "மாதம்", "ஆரம்பநிலை",
            "சில்லபஸ்", "சிலபஸ்", "பாடத்திட்டம்", "இன்டர்ன்ஷிப்", "இண்டர்ன்ஷிப்",
        ]):
            preferences.append("courses")
        if any(word in text for word in [
            "service", "services", "chatbot", "consulting", "digital marketing",
            "ai agent", "business solution", "சேவை", "சாட்பாட்",
        ]):
            preferences.append("services")
        if any(word in text for word in [
            "product", "lead flux", "leadflux", "ai crm", "career mate",
            "college gpt", "academy", "தயாரிப்பு",
        ]):
            preferences.append("products")
        if any(word in text for word in ["founder", "senthil", "நிறுவனர்"]):
            preferences.append("founder")
        if any(word in text for word in [
            "company", "digidara", "iso", "certification", "நிறுவனம்",
        ]):
            preferences.append("company")
        if preferences:
            return preferences
    return []


def _seed_docs_for(lang: str):
    return ALL_SEED_DOCS_TA if _normalize_lang(lang) == "ta" else ALL_SEED_DOCS


def _load_tenant_chunks(db: Any, tenant_id: int, lang: str) -> List[Document]:
    """Reads one tenant's own uploaded chunks from `knowledge_chunks`.

    This is the only place a DB round trip happens in this module, and it
    only runs on a cache miss (first use after startup or after an upload
    invalidates the cache) — not on the per-turn retrieval hot path.
    """
    cursor = db.cursor()
    cursor.execute(
        """SELECT collection, doc_id, chunk_index, chunk_text, metadata_json, campaign_id
           FROM knowledge_chunks WHERE tenant_id=%s AND lang=%s
           ORDER BY doc_id, chunk_index""",
        (tenant_id, lang),
    )
    docs: List[Document] = []
    for row in cursor.fetchall():
        metadata = json.loads(row["metadata_json"]) if row.get("metadata_json") else {}
        if row.get("campaign_id") is not None:
            metadata["campaign_id"] = row["campaign_id"]
        docs.append(Document(
            f"{row['doc_id']}__{row['chunk_index']}", row["chunk_text"], row["collection"], metadata,
        ))
    return docs


def _build_corpus(lang: str = "en", tenant_id: Optional[int] = None, db: Any = None) -> List[Document]:
    """Builds one tenant's live-call corpus.

    The hardcoded DigiDARA seed content is DigiDARA's own business
    information (courses, pricing, founder, ISO certs) — it is only ever
    included for DigiDARA's own workspace (`DIGIDARA_TENANT_ID`) or
    for unscoped legacy callers that pass no `tenant_id` at all
    (today's pre-multi-tenant behavior, preserved for `chat.py`/`call.py`/
    `groq_service.py`). Every other tenant's corpus is built purely
    from its own uploaded `knowledge_chunks` — DigiDARA's content never
    bleeds into another tenant's live calls, even as a "starter"
    default.
    """
    lang_key = _normalize_lang(lang)
    cache_key = (tenant_id, lang_key)
    if cache_key in _CORPUS_CACHE:
        return _CORPUS_CACHE[cache_key]

    include_seed = tenant_id is None or tenant_id == DIGIDARA_TENANT_ID
    corpus: List[Document] = []
    if include_seed:
        for collection, docs in _seed_docs_for(lang_key).items():
            for doc in docs:
                corpus.append(Document(doc["id"], doc["text"], collection, doc.get("metadata", {})))

    if tenant_id is not None:
        if db is not None:
            own = _load_tenant_chunks(db, tenant_id, lang_key)
            corpus.extend(own)
            # A document uploaded in only one language must still reach calls
            # in the other: an English-only offer was invisible to every Tamil
            # caller (2026-10-04), and tenant 21's English calls had no
            # knowledge at all because all 110 of its documents are Tamil
            # (2026-10-05). The model answers in the call's language either
            # way. Skipped when the call's own language has that document.
            other_lang = "en" if lang_key == "ta" else "ta"
            own_docs = {doc.id.rsplit("__", 1)[0] for doc in own}
            corpus.extend(
                doc for doc in _load_tenant_chunks(db, tenant_id, other_lang)
                if doc.id.rsplit("__", 1)[0] not in own_docs
            )
            print(f"[InMemoryKB] Loaded {len(corpus)} {lang_key} documents into RAM for tenant {tenant_id}.")
        else:
            print(
                f"[InMemoryKB] tenant_id={tenant_id} requested with no db connection — "
                f"serving {'the DigiDARA baseline' if include_seed else 'an empty corpus'} for this build."
            )
    else:
        print(f"[InMemoryKB] Loaded {len(corpus)} {lang_key} documents into RAM.")

    _CORPUS_CACHE[cache_key] = corpus
    return corpus


def _visible_to_campaign(doc: Document, campaign_id: Optional[int]) -> bool:
    """A document scoped to one campaign is only for that campaign's calls.

    campaign_id None means "no campaign filter" (dashboard chat, Playground,
    legacy callers): everything stays visible, exactly as before scoping."""
    if campaign_id is None:
        return True
    scope = doc.metadata.get("campaign_id")
    return scope is None or int(scope) == int(campaign_id)


def _scoped_to_campaign(doc: Document, campaign_id: Optional[int]) -> bool:
    """True for a document the tenant limited to exactly this campaign."""
    scope = doc.metadata.get("campaign_id")
    return campaign_id is not None and scope is not None and int(scope) == int(campaign_id)


def _for_campaign(corpus: List[Document], campaign_id: Optional[int]) -> List[Document]:
    if campaign_id is None:
        return corpus
    return [doc for doc in corpus if _visible_to_campaign(doc, campaign_id)]


class _BM25Index:
    def __init__(self, corpus: List[Document], k1: float = 1.5, b: float = 0.75):
        self._docs = corpus
        self._k1, self._b = k1, b
        self._tf: List[Dict[str, float]] = []
        self._df: Dict[str, int] = {}
        self._avgdl = 0.0
        self._N = len(corpus)
        self._build()

    def _build(self):
        total_len = 0
        for doc in self._docs:
            tokens = _tokenize(doc.text)
            total_len += len(tokens)
            tf: Dict[str, float] = {}
            for t in tokens:
                tf[t] = tf.get(t, 0) + 1
            self._tf.append(tf)
            for t in set(tokens):
                self._df[t] = self._df.get(t, 0) + 1
        self._avgdl = total_len / max(self._N, 1)

    def query(self, q: str, top_k: int = 4) -> List[Tuple[float, Document]]:
        tokens = _tokenize(q)
        if not tokens:
            return []
        scores = [0.0] * self._N
        for token in tokens:
            df = self._df.get(token, 0)
            if df == 0:
                continue
            idf = math.log((self._N - df + 0.5) / (df + 0.5) + 1)
            for i, tf_map in enumerate(self._tf):
                tf = tf_map.get(token, 0)
                if tf == 0:
                    continue
                dl = sum(tf_map.values())
                score = idf * (tf * (self._k1 + 1)) / (
                    tf + self._k1 * (1 - self._b + self._b * dl / self._avgdl)
                )
                scores[i] += score
        ranked = sorted(enumerate(scores), key=lambda x: x[1], reverse=True)
        return [(scores[i], self._docs[i]) for i, s in ranked[:top_k] if s > 0]


_INDEX_CACHE: Dict[Tuple[Optional[int], str], _BM25Index] = {}


def get_index(lang: str = "en", tenant_id: Optional[int] = None, db: Any = None) -> _BM25Index:
    lang_key = _normalize_lang(lang)
    cache_key = (tenant_id, lang_key)
    if cache_key not in _INDEX_CACHE:
        corpus = _build_corpus(lang_key, tenant_id, db)
        _INDEX_CACHE[cache_key] = _BM25Index(corpus)
        label = f"tenant {tenant_id}" if tenant_id is not None else "shared baseline"
        print(f"[InMemoryKB] {lang_key} BM25 index built for {label}.")
    return _INDEX_CACHE[cache_key]


def invalidate_tenant_index(tenant_id: int, lang: Optional[str] = None) -> None:
    """Evicts a stale cached corpus/index after an tenant's knowledge
    base changes, so the next call rebuilds it from `knowledge_chunks`."""
    langs = [_normalize_lang(lang)] if lang else ["en", "ta"]
    for lang_key in langs:
        cache_key = (tenant_id, lang_key)
        _CORPUS_CACHE.pop(cache_key, None)
        _INDEX_CACHE.pop(cache_key, None)
        for core_key in [key for key in _CORE_FACTS_CACHE if key[:2] == cache_key]:
            _CORE_FACTS_CACHE.pop(core_key, None)
    _SYNONYM_CACHE.pop(tenant_id, None)


_SIMPLE_TURNS = {
    "yes", "yeah", "yep", "sure", "ok", "okay", "alright", "fine",
    "no", "nope", "not really", "got it", "i see", "understood",
    "of course", "definitely", "absolutely", "sounds good", "perfect",
    "great", "nice", "cool", "thank you", "thanks", "bye", "goodbye",
    "next week", "next month", "tomorrow", "today",
    "monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday",
    "morning", "evening", "afternoon",
    "ஆமா", "சரி", "ஓகே", "இல்ல", "இல்லை", "நன்றி", "சரிங்க", "ஆமாங்க", "பரவாயில்ல",
}

_KNOWLEDGE_NOUNS = {
    "course", "courses", "internship", "internships", "fee", "fees", "cost",
    "price", "service", "services", "product", "products", "certificate",
    "training", "program", "programs", "batch", "syllabus", "founder",
    "contact", "location", "address", "demo", "enroll", "register",
    "chatbot", "agent", "consulting", "digital", "marketing", "python",
    "data", "science", "analytics", "ai", "ml", "genai", "placement",
    "job", "career", "office", "phone", "whatsapp", "duration", "details",
    "evlo", "evalo", "enga",
    "கோர்ஸ்", "இண்டர்ன்ஷிப்", "கட்டணம்", "முகவரி", "தொடர்பு", "வேலைவாய்ப்பு",
}


def is_simple_turn(text: str) -> bool:
    normalized = text.strip().lower().rstrip(".,!?")
    if normalized in _SIMPLE_TURNS:
        return True
    words = normalized.split()
    if len(words) <= 2:
        if any(w in _KNOWLEDGE_NOUNS for w in words):
            return False
        return True
    if len(words) == 3 and "?" not in text:
        if any(w in _KNOWLEDGE_NOUNS for w in words):
            return False
        return True
    return False


# Questions that ask about the business as a whole rather than one named
# thing: "what do you offer", "any offers", "tell me more", "what information
# do you have". This is language knowledge (English, Tamil and Tanglish), not
# tenant knowledge, so it is the same for every tenant. Keyword retrieval
# cannot answer them -- there is nothing specific to match.
_GENERIC_INQUIRY_RE = re.compile("|".join([
    r"\boffers?\b", r"\boffering\b", "ஆஃபர்", "ஆபர்", "சலுகை",
    r"\bwhat\s+(?:do|can|will)\s+(?:you|u)\s+(?:offer|have|provide|sell|do|give|help)",
    r"\bwhat(?:'s|\s+is|\s+are)\s+(?:available|offered|on\s+offer)",
    r"\bwhat\s+(?:services|products|courses|plans|packages|options|things)\b",
    r"\btell\s+me\s+(?:more\s+)?about\b",
    r"\b(?:any|what|more|full|all|some|limited)\s+(?:details|information|info)\b",
    r"\babout\s+(?:your|the)\s+(?:company|business|shop|clinic|store|firm)\b",
    r"என்ன\s*(?:இருக்கு|இருக்கிறது|உள்ளது|செய்வீங்க|செய்றீங்க|பண்ணுவீங்க|பண்றீங்க|"
    r"பண்ணறாங்க|செய்யறாங்க|தருவீங்க|தர்றீங்க)",
    "இன்ஃபர்மேஷன்", "இன்பர்மேஷன்", "டீடெயில்ஸ்", "டீடெய்ல்ஸ்", "தகவல்", "விவரம்",
    r"(?:பத்தி|பற்றி)\s*சொல்ல",
]), re.IGNORECASE)


def is_generic_inquiry(text: str) -> bool:
    """Whether the caller's current turn asks about the business as a whole.

    Only the caller's own words count: `knowledge_query_for_turn` folds the
    assistant's previous sentence onto the end of the query, and what the
    assistant just said must not make the next question look general.
    """
    current_turn = (text or "").lower().split("(assistant had just said:", 1)[0]
    return bool(_GENERIC_INQUIRY_RE.search(current_turn))


# DigiDARA's own overview documents, in the order that best answers "what do
# you offer": the courses first, then who it is, then internships/services and
# how to reach or join. Only used for DigiDARA's own workspace.
# Contact details right after the courses: call 237 (2026-10-05) asked for the
# office address with a garbled transcript, the per-turn lookup missed, and the
# overview (which only fits ~3 docs) had no address, so the reply was "I don't
# have the exact address". Exact facts callers ask for most must always be there.
_DIGIDARA_CORE_PRIORITY = (
    "courses_overview", "contact_details", "company_overview",
    "internship_overview", "services_overview", "pricing_info",
    "enrollment_process", "book_demo", "products_overview",
    "career_support_overview",
)

_CORE_FACTS_CACHE: Dict[Tuple[Optional[int], str, int, Optional[int]], str] = {}
_CORE_FACTS_DEFAULT_CHARS = 1400
_CORE_FACTS_PER_DOC_CHARS = 360


def _overview_chars() -> int:
    """Character budget for a tenant's overview (TAMIL_CORE_FACTS_MAX_CHARS)."""
    raw = (os.getenv("TAMIL_CORE_FACTS_MAX_CHARS") or "").split("#", 1)[0].strip()
    try:
        value = int(raw) if raw else _CORE_FACTS_DEFAULT_CHARS
    except ValueError:
        value = _CORE_FACTS_DEFAULT_CHARS
    return min(max(value, 300), 3000)


def _trim_fact(text: str, limit: int) -> str:
    """Whole-word / whole-sentence trim so a fact is never cut mid-word."""
    text = re.sub(r"\s+", " ", text or "").strip()
    if len(text) <= limit:
        return text
    head = text[:limit]
    boundary = max(head.rfind(". "), head.rfind("? "), head.rfind("; "), head.rfind(" "))
    return (head[:boundary] if boundary > limit * 0.5 else head).rstrip(" ,;:-")


def _select_core_docs(corpus: List[Document], tenant_id: Optional[int]) -> List[Document]:
    """The documents that best describe a tenant as a whole, most useful first.

    1. Anything the tenant pinned (`metadata.core` true on the document).
    2. For DigiDARA only, its own overview documents in a fixed order.
    3. Then the first chunk of every document, taking one collection at a time
       in turn, so every topic the tenant uploaded gets represented before any
       single topic gets a second document.
    Deterministic and free of any tenant-specific words.
    """
    ordered: List[Document] = []
    seen = set()

    def add(doc: Document) -> None:
        if doc.id not in seen:
            seen.add(doc.id)
            ordered.append(doc)

    for doc in corpus:
        if str(doc.metadata.get("core", "")).strip().lower() in {"true", "1", "yes"}:
            add(doc)
    # Any tenant: its contact document(s) next, for the same reason as
    # contact_details in _DIGIDARA_CORE_PRIORITY.
    for doc in corpus:
        if "contact" in doc.collection.lower() and doc.id.endswith("__0"):
            add(doc)
    if _is_digidara(tenant_id):
        by_canonical: Dict[str, Document] = {}
        for doc in corpus:
            by_canonical.setdefault(_canonical_id(doc), doc)
        for canonical in _DIGIDARA_CORE_PRIORITY:
            if canonical in by_canonical:
                add(by_canonical[canonical])

    first_chunks: Dict[str, List[Document]] = {}
    seen_docs = set()
    for doc in corpus:
        base = doc.id.rsplit("__", 1)[0]
        if base in seen_docs:
            continue
        seen_docs.add(base)
        first_chunks.setdefault(doc.collection, []).append(doc)
    queues = [list(docs) for docs in first_chunks.values()]
    while any(queues):
        for queue in queues:
            if queue:
                add(queue.pop(0))
    return ordered


# 16k covers every tenant's knowledge base today (tenant 21: ~14.6k Tamil);
# above it, the overview + per-turn retrieval path is still used.
_FULL_KNOWLEDGE_DEFAULT_TOKENS = 16000


def _full_knowledge_budget() -> int:
    raw = (os.getenv("FULL_KNOWLEDGE_MAX_TOKENS") or "").split("#", 1)[0].strip()
    try:
        value = int(raw) if raw else _FULL_KNOWLEDGE_DEFAULT_TOKENS
    except ValueError:
        value = _FULL_KNOWLEDGE_DEFAULT_TOKENS
    return min(max(value, 0), 20000)


def get_full_knowledge(
    lang: str = "ta", tenant_id: Optional[int] = None, db: Any = None,
    campaign_id: Optional[int] = None, max_tokens: Optional[int] = None,
) -> Optional[str]:
    """The tenant's whole knowledge base, when it is small enough to give the
    model in full at call start -- otherwise None (use per-turn retrieval).

    Keyword retrieval on the speech transcript kept missing on real calls:
    call 238 (2026-10-05) asked for the office address three times -- ASR
    wrote "ஆஃபீஸ் அடுத்தது" (not a synonym the index knew), the lookup
    returned ISO certificates, and the model said it had no address. With the
    whole knowledge base in the session the model answers from what it
    heard, with nothing to look up and nothing to miss. DigiDARA's is ~4k
    tokens (Tamil) / ~6.6k (English); the session prefix is cached after the
    first turn. FULL_KNOWLEDGE_MAX_TOKENS=0 turns this off.
    """
    from app.utils.token_estimator import estimate_prompt_tokens

    # max_tokens: a caller with a larger context (the Gemini Live test path,
    # 128k) may raise the limit; None keeps the production budget unchanged.
    budget = _full_knowledge_budget() if max_tokens is None else max(0, int(max_tokens))
    if budget <= 0:
        return None
    lang_key = _normalize_lang(lang)
    corpus = _for_campaign(_build_corpus(lang_key, tenant_id, db), campaign_id)
    if not corpus:
        return None
    lines = [
        "COMPLETE BUSINESS KNOWLEDGE (approved facts). This is everything you "
        "know about this business. Answer every question from it directly, in "
        "your own words; never say you don't have information that appears "
        "here, and never read it out verbatim:"
    ]
    seen = set()
    for doc in corpus:
        text = re.sub(r"\s+", " ", doc.text or "").strip()
        key = text.casefold()
        if not text or key in seen:
            continue
        seen.add(key)
        lines.append(f"- [{doc.collection}] {text}")
    full = "\n".join(lines)
    return full if estimate_prompt_tokens(full) <= budget else None


def get_core_facts(
    lang: str = "ta", tenant_id: Optional[int] = None, db: Any = None,
    max_chars: Optional[int] = None, campaign_id: Optional[int] = None,
) -> str:
    """A short, approved overview of ONE tenant, built from that tenant's own
    knowledge base only.

    Tamil calls start with no business knowledge in the prompt (retrieval is
    per turn), so any question the keyword search misses left the model with
    nothing and it answered "I have limited information". This overview is
    the floor: what the business is and offers, in the tenant's own words.
    Nothing here is DigiDARA-specific for other tenants, and DigiDARA's
    content is never included for them (see `_build_corpus`).
    """
    lang_key = _normalize_lang(lang)
    budget = min(max(int(max_chars), 300), 3000) if max_chars else _overview_chars()
    cache_key = (tenant_id, lang_key, budget, campaign_id)
    if cache_key in _CORE_FACTS_CACHE:
        return _CORE_FACTS_CACHE[cache_key]
    corpus = _for_campaign(_build_corpus(lang_key, tenant_id, db), campaign_id)
    header = (
        "Business overview (approved facts). Use them to say what this business "
        "offers and to answer general questions; do not read them out verbatim, "
        "and rely on the per-question knowledge for specifics:"
    )
    lines = [header]
    used = len(header)
    for doc in _select_core_docs(corpus, tenant_id):
        fact = _trim_fact(doc.text, _CORE_FACTS_PER_DOC_CHARS)
        if not fact:
            continue
        line = f"- [{doc.collection}] {fact}"
        remaining = budget - used - 1
        if len(line) > remaining:
            if remaining < 160:
                break
            line = _trim_fact(line, remaining)
        lines.append(line)
        used += len(line) + 1
    result = "\n".join(lines) if len(lines) > 1 else ""
    if result:
        # An empty overview is not cached: a tenant that has not uploaded
        # anything yet (or a build with no db) may have content next call.
        _CORE_FACTS_CACHE[cache_key] = result
    return result


def search(
    query: str, lang: str = "en", top_k: int = 3, min_score: float = 0.2,
    tenant_id: Optional[int] = None, db: Any = None, campaign_id: Optional[int] = None,
) -> str:
    """BM25 search — 0.1-0.2ms, no network, no ChromaDB.

    Pass `tenant_id` (and a `db` connection) to search that
    tenant's own uploaded content. DigiDARA's own hardcoded content
    is only included for DigiDARA's own workspace (`DIGIDARA_TENANT_ID`)
    or for callers that omit `tenant_id` entirely (today's pre-
    multi-tenant behavior, kept for existing callers that don't yet pass
    one) — every other tenant gets a corpus built purely from its
    own uploads, never DigiDARA's business content as a fallback.
    """
    if is_simple_turn(query):
        return ""
    lang_key = _normalize_lang(lang)
    index = get_index(lang_key, tenant_id, db)
    expanded_query = _expand_query(query, lang_key, tenant_id, db)
    # Wide net, not just top_k*4: every additional query-expansion entry
    # this file has ever gained has, at least once, pushed the one
    # relevant-but-not-top-scoring document (its collection dominated by
    # some unrelated inflated term, e.g. "enrollment" mentioned once
    # outscoring the real course-topic doc) out of a narrower candidate
    # pool before the collection filter below even got a chance to see
    # it. A tenant's corpus here is realistically dozens of documents, so
    # scanning generously more of it costs nothing measurable.
    results = index.query(expanded_query, top_k=max(top_k * 4, top_k, 60))
    # One shared index per tenant; another campaign's documents are dropped
    # here rather than kept in a separate index per campaign.
    results = [item for item in results if _visible_to_campaign(item[1], campaign_id)]
    # The collection preferences and course-name hints below are written for
    # DigiDARA's own collections ("courses", "pricing", ...). Another tenant's
    # documents are named by that tenant, so for them retrieval is left to
    # BM25 plus their own synonyms rather than filtered by DigiDARA's names.
    preferred = (
        _preferred_collections(query, lang_key) if _is_digidara(tenant_id) else []
    )
    if preferred:
        # A strong signal like "syllabus" means the caller wants THAT
        # collection specifically -- a same-turn mention of an unrelated
        # word (the assistant's own prior menu offering "fees" alongside
        # "syllabus", say) can otherwise out-score it under plain BM25,
        # since a soft additive boost is too small to overcome a large raw
        # score gap. Hard-filter to just the preferred collection(s)
        # whenever they actually have a candidate, instead of merely
        # re-ranking around the noise; fall back to the full list only if
        # the preferred collection has nothing at all, so this never turns
        # a real result into silence.
        in_preferred = [
            item for item in results
            if item[1].collection in preferred or _scoped_to_campaign(item[1], campaign_id)
        ]
        results = in_preferred if in_preferred else results
        # Within the preferred collection, a specific course name mentioned
        # in the query (surviving Tamil ASR as English loanwords -- see
        # _course_topic_hint) pins the result to THAT course's own doc.
        # Without this, a generic courses-collection doc (business
        # masterclass, registration links, ...) can still outscore the one
        # doc that actually answers a multi-course conversation's syllabus
        # question, since raw BM25 term overlap doesn't know which course
        # the caller meant.
        current_turn = query.split("(Assistant had just said:", 1)[0]
        caller_topic = _course_topic_hint(current_turn)
        asks_for_list = (
            "courses" in preferred
            and _TA_COURSE_LIST_QUESTION_RE.search(current_turn)
            and not _OTHER_COURSE_INTENT_RE.search(current_turn)
            and (not caller_topic or _MANY_COURSES_RE.search(current_turn))
        )
        if not asks_for_list:
            topic = caller_topic or _course_topic_hint(query)
            if topic:
                in_topic = [item for item in results if topic in item[1].id]
                results = in_topic if in_topic else results
        results = sorted(results, key=lambda item: item[0], reverse=True)
        if asks_for_list:
            # Call 229: "என்னென்ன கோர்ஸ்?" then "வேற கோர்ஸ் இல்லையா?" got only
            # AI/ML -- the assistant had named it, which pinned the topic.
            listing = [
                item for item in results
                if item[1].id.replace("ta_", "", 1) in _COURSE_LIST_DOC_IDS
            ]
            results = listing + [item for item in results if item not in listing]
    elif _is_digidara(tenant_id):
        # English has no collection preferences, so a named course was left
        # to raw BM25: call 226's "topics covered in the AI Engineer course"
        # returned testimonials (matched on "topics") instead of the AI
        # Systems Engineer curriculum, and the assistant said it had no
        # topic list. Lead with the named course's own doc(s), keep the rest.
        current_turn = query.split("(Assistant had just said:", 1)[0]
        caller_topic = _course_topic_hint(current_turn)
        asks_for_list = (
            _COURSE_LIST_QUESTION_RE.search(current_turn)
            and not _OTHER_COURSE_INTENT_RE.search(current_turn)
            and (not caller_topic or _MANY_COURSES_RE.search(current_turn))
        )
        if asks_for_list:
            # A list question gets the full course list first, even when it
            # names a course ("apart from digital marketing, what other
            # courses...") or the assistant's last line did. Call 228 pinned
            # Digital Marketing instead: one answer left out AI Systems
            # Engineer, the next said it could "only confirm" Digital Marketing.
            # Call 227: without the pin, "what are the available courses
            # currently?" matched "What is DigiDARA" instead of the list.
            listing = [item for item in results if item[1].id in _COURSE_LIST_DOC_IDS]
            results = listing + [item for item in results if item not in listing]
        else:
            topic = caller_topic or _course_topic_hint(query)
            if topic:
                in_topic = [item for item in results if topic in item[1].id]
                results = in_topic + [item for item in results if item not in in_topic]
    # A document the tenant limited to this campaign was written for exactly
    # these calls: when it matches at all it leads (2026-10-04: a Tamil "any
    # offer?" matched the inbound-only offer at 3.2 but DigiDARA's generic
    # company doc at 6.3 on broad expansion words, burying the real answer).
    top_score = results[0][0] if results else 0.0
    scoped = [
        item for item in results
        if _scoped_to_campaign(item[1], campaign_id) and item[0] >= 0.35 * top_score
    ]
    if scoped:
        results = scoped + [item for item in results if item not in scoped]
    results = results[:top_k]
    # One document far ahead of the rest is the answer, even to a question
    # that sounds general ("any special offer this week?" matched the
    # tenant's offer doc at 19.0 vs 4.2, yet the overview was put first).
    dominant_match = bool(results) and (
        len(results) == 1
        or results[0][0] >= 2 * results[1][0]
        or _scoped_to_campaign(results[0][1], campaign_id)
    )
    if _is_digidara(tenant_id):
        header = "DigiDara Tamil Knowledge Base:" if lang_key == "ta" else "DigiDara Knowledge Base:"
    else:
        # Never brand another tenant's facts as DigiDARA's.
        header = "Tamil Knowledge Base:" if lang_key == "ta" else "Knowledge Base:"
    match_lines = []
    used_texts = set()
    for score, doc in results:
        if score >= min_score:
            text = doc.text[:500] if len(doc.text) > 500 else doc.text
            match_lines.append(f"- {text}")
            used_texts.add(doc.text)
    generic = is_generic_inquiry(query)
    overview_lines = []
    # Keyword search cannot answer "what do you offer?" / "tell me more": those
    # questions name nothing to match, or match an incidental word. Whenever the
    # caller asks such a general question -- or nothing matched at all -- also
    # hand the model this tenant's own overview, so it never has to say it has
    # no information about a business whose knowledge base is loaded.
    if generic or not match_lines:
        overview = get_core_facts(lang_key, tenant_id, db, campaign_id=campaign_id)
        for overview_line in overview.splitlines()[1:]:
            fact = overview_line[2:] if overview_line.startswith("- ") else overview_line
            if overview_line.strip() and not any(fact[:60] in text for text in used_texts):
                overview_lines.append(overview_line)
    # For a general question the overview leads: the per-turn context is length
    # limited, and an incidental keyword hit (call 202: a registration form
    # matched on the word "offer") must not push the real answer out of it.
    body = (
        overview_lines + match_lines if generic and not dominant_match
        else match_lines + overview_lines
    )
    return "\n".join([header] + body) if body else ""


def get_full_context_for_system_prompt(lang: str = "en") -> str:
    """Returns compact DigiDara knowledge for injection into the system prompt once per call."""
    lang_key = _normalize_lang(lang)
    corpus = _build_corpus(lang_key)

    if lang_key == "ta":
        lines = ["=== DigiDara Technologies Tamil Knowledge Base ==="]
        priority_collections = [
            "company", "courses", "internships", "services", "products",
            "career", "pricing", "contact", "enrollment", "founder",
        ]
        seen_collections = set()
        for collection in priority_collections:
            for doc in corpus:
                if doc.collection == collection and collection not in seen_collections:
                    seen_collections.add(collection)
                    lines.append(f"\n[{doc.collection.upper()}]\n{doc.text[:1800]}")
                    break
        return "\n".join(lines)

    priority_ids = [
        "company_overview", "company_quick_facts", "company_mission_vision",
        "courses_overview", "course_genai_agentic", "course_ai_ml",
        "course_data_science", "course_digital_marketing",
        "internship_overview", "internship_tracks",
        "services_overview", "products_overview",
        "career_support_overview", "contact_details",
        "book_demo", "pricing_info", "founder_profile",
    ]
    lines = ["=== DigiDara Technologies Knowledge Base ==="]
    seen = set()
    for doc in corpus:
        if doc.id in priority_ids and doc.id not in seen:
            seen.add(doc.id)
            lines.append(f"\n[{doc.collection.upper()}]\n{doc.text}")
    return "\n".join(lines)


_FAST_CONTEXT_PRIORITY = (
    "pricing_info",
    "contact_details",
    "book_demo",
    "enrollment_process",
    "company_overview",
    "courses_overview",
    "course_data_science",
    "course_ai_ml",
    "course_genai_agentic",
    "course_digital_marketing",
    "course_python_fullstack",
    "course_ai_managers",
    "uploaded_ai_systems_engineer",
    "uploaded_business_masterclass",
    "internship_overview",
    "internship_tracks",
    "services_overview",
    "products_overview",
    "career_support_overview",
    "founder_profile",
)


def _canonical_id(doc: Document) -> str:
    return str(doc.metadata.get("canonical_id") or doc.id)


def get_fast_context(
    lang: str = "en", max_chars: int = 7000,
    tenant_id: Optional[int] = None, db: Any = None, campaign_id: Optional[int] = None,
) -> str:
    """Small approved bilingual core injected once per call, at call start.

    DigiDARA's own curated "approved facts" (the `source_marker`/priority-id
    filtering below) apply only to DigiDARA's own workspace — or to
    unscoped legacy callers that pass no `tenant_id`, preserving
    today's behavior for them. A customer tenant gets everything
    from its own corpus instead, since `_build_corpus` already excludes
    DigiDARA's content for any tenant other than DigiDARA's own —
    there's no separate "approved" curation step needed for a tenant's own
    uploads, and none of DigiDARA's business facts get injected as a
    fallback.
    """
    lang_key = _normalize_lang(lang)
    corpus = _for_campaign(_build_corpus(lang_key, tenant_id, db), campaign_id)
    is_digidara = tenant_id is None or tenant_id == DIGIDARA_TENANT_ID

    if is_digidara:
        source_marker = "user_master_knowledge_tamil" if lang_key == "ta" else "user_master_knowledge"
        approved = [
            doc
            for doc in corpus
            if doc.metadata.get("source") == source_marker
            or doc.id in {"pricing_info", "contact_details", "book_demo", "enrollment_process"}
        ]
        priority = {canonical_id: rank for rank, canonical_id in enumerate(_FAST_CONTEXT_PRIORITY)}
        selected = sorted(
            approved,
            key=lambda doc: (priority.get(_canonical_id(doc), len(priority)), _canonical_id(doc)),
        )
        preamble = (
            "DigiDARA approved facts. Use them to answer the latest question; "
            "do not read or list this text verbatim:"
        )
    else:
        selected = corpus
        preamble = (
            "Approved facts. Use them to answer the latest question; "
            "do not read or list this text verbatim:"
        )

    lines = [preamble]
    seen = set()
    for doc in selected:
        canonical_id = _canonical_id(doc)
        if canonical_id in seen:
            continue
        addition = f"\n[{doc.collection}:{canonical_id}] {doc.text}"
        if sum(len(line) for line in lines) + len(addition) > max_chars:
            continue
        seen.add(canonical_id)
        lines.append(addition)
    return "".join(lines) if len(lines) > 1 else ""
