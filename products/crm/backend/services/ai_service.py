import json
import re
from datetime import datetime
from flask import current_app

from services.billing_usage_service import record_usage


STRONG_NEGATIVE_NOTE_PATTERNS = (
    r"\bnot (?:currently |really |at all )?(?:interested|interest)\b",
    r"\bno longer interested\b",
    r"\bdo not contact\b",
    r"\bdon['’]?t contact\b",
    r"\bstop (?:calling|messaging|contacting)\b",
    r"\bwrong number\b",
    r"\balready (?:joined|enrolled) elsewhere\b",
    r"\bno (?:current )?(?:need|requirement|interest)\b",
    r"\b(?:cannot|can['’]?t|won['’]?t|will not|do not|don['’]?t|does not|doesn['’]?t)\s+(?:currently\s+|now\s+)?(?:join|enrol|enroll|register|start|proceed|pay)\b",
    r"\bnot (?:currently |now |yet )?(?:ready|planning|looking) to (?:join|enrol|enroll|register|start|proceed|pay)\b",
)
URGENCY_NOTE_PATTERN = re.compile(
    r"\b(?:immediate(?:ly)?|asap|right away|today|this week|at once|urgent(?:ly)?|earliest)\b",
    re.IGNORECASE,
)
COMMITMENT_NOTE_PATTERN = re.compile(
    r"\b(?:join|joining|enrol|enroll|register|start|buy|purchase|proceed|pay|admission|need|needs|needed|want|wants|ready)\b",
    re.IGNORECASE,
)
TRANSACTIONAL_NOTE_PATTERNS = (
    r"\b(?:ready|want|wants|need|needs) to (?:join|enrol|enroll|register|start|proceed|pay)\b",
    r"\b(?:join|enrol|enroll|register|book) me\b",
    r"\b(?:send|share) (?:the )?(?:payment|registration|enrolment|enrollment) link\b",
    r"\bhow (?:can|do) (?:i|we) (?:pay|join|enrol|enroll|register|proceed)\b",
)
INTEREST_NOTE_PATTERN = re.compile(
    r"\b(?:interested|fees?|pricing|price|cost|details?|brochure|syllabus|availability|batch)\b",
    re.IGNORECASE,
)
DEFERRED_INTENT_NOTE_PATTERN = re.compile(
    r"\b(?:(?:maybe|perhaps|possibly|might|may)\b.{0,32}\b(?:later|sometime|future)|"
    r"(?:join|joining|enrol|enroll|register|start|proceed|pay)\b.{0,20}\b(?:later|sometime|in the future))\b",
    re.IGNORECASE,
)


def _groq_models():
    configured = [
        current_app.config.get("GROQ_MODEL") or "openai/gpt-oss-120b",
        *(current_app.config.get("GROQ_FALLBACK_MODELS") or []),
    ]
    return list(dict.fromkeys(str(model).strip() for model in configured if str(model).strip()))


def _groq_json(prompt, tenant_id, usage_feature):
    """Return strict JSON, trying each configured model before failing."""
    from groq import Groq

    client = Groq(api_key=current_app.config["GROQ_API_KEY"])
    models = _groq_models()
    last_error = None
    for index, model in enumerate(models):
        try:
            chat = client.chat.completions.create(
                model=model,
                messages=[{"role": "user", "content": prompt}],
                temperature=0.1,
                response_format={"type": "json_object"},
            )
            content = chat.choices[0].message.content.strip()
            match = re.search(r"\{.*\}", content, re.DOTALL)
            data = json.loads(match.group(0) if match else content)
            record_usage(
                tenant_id, "ai", usage_feature, external_id=getattr(chat, "id", None),
                metadata={"model": model},
            )
            return data
        except Exception as exc:
            last_error = exc
            if index < len(models) - 1:
                current_app.logger.warning(
                    "Groq %s failed with model %s; trying fallback model %s: %s",
                    usage_feature, model, models[index + 1], exc,
                )
    if last_error:
        raise last_error
    raise RuntimeError("No Groq model is configured")


def _intent_in_excerpt(text):
    if any(re.search(pattern, text, re.IGNORECASE) for pattern in STRONG_NEGATIVE_NOTE_PATTERNS):
        return "cold"
    if any(re.search(pattern, text, re.IGNORECASE) for pattern in TRANSACTIONAL_NOTE_PATTERNS):
        return "hot"
    if URGENCY_NOTE_PATTERN.search(text) and COMMITMENT_NOTE_PATTERN.search(text):
        return "hot"
    if INTEREST_NOTE_PATTERN.search(text):
        return "warm"
    if DEFERRED_INTENT_NOTE_PATTERN.search(text):
        return "warm"
    return None


def note_intent_signal(notes):
    """Use the lead's stated intent, not a staff prompt or the CRM stage."""
    text = str(notes or "").casefold().strip()
    if not text:
        return None
    role_markers = list(re.finditer(r"\b(lead|customer|prospect|staff|agent|employee|sales)\s*:\s*", text))
    lead_excerpts = []
    for index, marker in enumerate(role_markers):
        if marker.group(1) in {"lead", "customer", "prospect"}:
            end = role_markers[index + 1].start() if index + 1 < len(role_markers) else len(text)
            lead_excerpts.append(text[marker.end():end])
    excerpts = lead_excerpts if lead_excerpts else [text]
    signals = []
    for excerpt in excerpts:
        for sentence in re.split(r"(?:\n+|(?<=[.!?;])\s+)", excerpt):
            signal = _intent_in_excerpt(sentence)
            if signal:
                signals.append(signal)
    # A later explicit rejection or commitment supersedes an older one. A
    # pricing question does not erase an earlier immediate joining request.
    decisive = next((signal for signal in reversed(signals) if signal in {"hot", "cold"}), None)
    return decisive or ("warm" if "warm" in signals else None)


def lead_scoring_context(lead, message_count=0, successful_messages=0, open_tasks=0):
    score = 20
    factors = []
    source_scores = {"whatsapp": 22, "chatbot": 20, "website": 18, "email": 14, "inperson": 16}
    source_score = source_scores.get((lead.source or "").lower(), 10)
    score += source_score
    factors.append(f"Source quality +{source_score}")
    if lead.phone:
        score += 8
        factors.append("Phone available +8")
    if lead.email:
        score += 6
        factors.append("Email available +6")
    if lead.notes and len(lead.notes) > 20:
        score += 8
        factors.append("Detailed notes +8")
    if lead.deal_value:
        value_score = min(12, int(lead.deal_value or 0) // 25000)
        score += value_score
        factors.append(f"Deal value +{value_score}")
    score += min(12, message_count * 3)
    if message_count:
        factors.append(f"Communication volume +{min(12, message_count * 3)}")
    score += min(10, successful_messages * 4)
    if successful_messages:
        factors.append(f"Delivered messages +{min(10, successful_messages * 4)}")
    score -= min(12, open_tasks * 3)
    if open_tasks:
        factors.append(f"Open tasks -{min(12, open_tasks * 3)}")
    score = max(0, min(100, score))
    note_signal = note_intent_signal(lead.notes)
    if note_signal == "hot":
        score = max(score, 82)
        tag = "hot"
        factors.append("Notes show immediate or transactional intent")
    elif note_signal == "cold":
        score = min(score, 30)
        tag = "cold"
        factors.append("Notes show explicit negative intent")
    elif note_signal == "warm":
        score = max(50, min(score, 74))
        tag = "warm"
        factors.append("Notes show active information or pricing interest")
    else:
        score = min(score, 30)
        tag = "cold"
        factors.append("Notes do not establish current buying intent")
    action = next_best_action(lead, score, tag, message_count, open_tasks)
    return {
        "tag": tag,
        "score": score,
        "reason": f"{tag.title()} lead with {score}/100 score based primarily on conversation notes, with supporting CRM context.",
        "factors": "; ".join(factors),
        "next_best_action": action,
    }


def next_best_action(lead, score, tag, message_count=0, open_tasks=0):
    interest = lead.course_name or lead.internship_name or lead.business_requirement or lead.service
    if tag == "cold":
        return "Review the conversation notes and respect any request not to be contacted."
    if lead.status == "new":
        return f"Contact the lead today and confirm interest in {interest}."
    if open_tasks:
        return "Complete the open task before sending another follow-up."
    if tag == "hot" or score >= 75:
        return "Call or WhatsApp now, answer objections, and move the lead to qualified or won."
    if tag == "warm":
        return f"Send a helpful follow-up with details, pricing, or next steps for {interest}."
    if message_count == 0:
        return "Send the first introduction message and ask one qualifying question."
    return "Use a softer nurture message and pause if there is no response."


def classify_lead(lead, message_count=0, successful_messages=0, open_tasks=0):
    fallback = lead_scoring_context(lead, message_count, successful_messages, open_tasks)
    if not str(lead.notes or "").strip():
        return fallback
    key = current_app.config.get("GROQ_API_KEY")
    if not key:
        return fallback
    try:
        prompt = (
            "You classify CRM sales leads using only the supplied facts. The notes are the primary intent signal: "
            "identify urgency, explicit interest, requested callbacks or demos, pricing questions, purchase timing, "
            "decision authority, objections, and negative or low-intent language. Never invent missing intent. "
            "Stage, source, contact details, and activity are context for the next action, not evidence of buying intent; "
            "changing stage alone must never change hot/warm/cold priority. "
            "Return only valid JSON with tag, score, reason, factors, and next_best_action. "
            "tag must be exactly hot, warm, or cold; score must be an integer from 0 to 100. "
            "Classification rules, in priority order: (1) Cold when notes explicitly say not interested (including informal "
            "wording such as 'not interest'), not ready, cannot join now, do not contact, wrong number, or no requirement. "
            "Negation applies to the intent phrase: 'not interested to join immediately' is Cold, never Hot. A tentative "
            "future possibility such as 'maybe join later' is not immediate commitment and cannot make a lead Hot. "
            "(2) Hot when notes affirmatively say the person wants, needs, or is ready to join, "
            "enrol, register, start, proceed, or pay immediately, today, this week, ASAP, or at the earliest; this remains "
            "hot even when the stage is New. A payment/registration request is also hot. (3) A fees, pricing, brochure, "
            "or details enquiry without commitment or urgency is warm. (4) Cold means weak, unclear, or no current intent. "
            "Do not call a lead hot unless the notes themselves contain clear immediate or transactional intent. "
            "Do not downgrade explicit immediate joining intent because profile fields are incomplete. "
            f"Name: {lead.name}; category: {lead.lead_category}; service: {lead.service}; source: {lead.source}; "
            f"stage: {lead.status}; deal_value: {lead.deal_value}; notes: {lead.notes}; "
            f"message_count: {message_count}; successful_messages: {successful_messages}; open_tasks: {open_tasks}"
        )
        data = _groq_json(prompt, getattr(lead, "tenant_id", None), "lead_scoring")
        tag = str(data.get("tag") or fallback["tag"]).strip().lower()
        if tag not in {"hot", "warm", "cold"}:
            tag = fallback["tag"]
        result = {
            "tag": tag,
            "score": max(0, min(100, int(data.get("score", fallback["score"])))),
            "reason": data.get("reason", fallback["reason"]),
            "factors": data.get("factors", fallback["factors"]),
            "next_best_action": data.get("next_best_action", fallback["next_best_action"]),
        }
        note_signal = note_intent_signal(lead.notes)
        if note_signal == "hot":
            result.update(
                tag="hot",
                score=max(result["score"], 82),
                reason="Hot lead because the notes show immediate or transactional intent.",
                factors=fallback["factors"],
                next_best_action=next_best_action(lead, max(result["score"], 82), "hot", message_count, open_tasks),
            )
        elif note_signal == "cold":
            result.update(
                tag="cold",
                score=min(result["score"], 30),
                reason="Cold lead because the notes contain an explicit negative-intent instruction.",
                factors=fallback["factors"],
                next_best_action=next_best_action(lead, min(result["score"], 30), "cold", message_count, open_tasks),
            )
        elif note_signal == "warm":
            warm_score = max(50, min(result["score"], 74))
            result.update(
                tag="warm",
                score=warm_score,
                reason="Warm lead because the notes show an enquiry without immediate commitment.",
                factors=fallback["factors"],
                next_best_action=next_best_action(lead, warm_score, "warm", message_count, open_tasks),
            )
        elif result["tag"] == "hot":
            # An LLM cannot promote a lead solely from its CRM stage or source.
            result = fallback
        return result
    except Exception:
        current_app.logger.exception(
            "Lead priority classification failed for tenant %s; deterministic scoring was used",
            getattr(lead, "tenant_id", None),
        )
        return fallback


def classify_lead_type(notes, tenant_id=None):
    """Classify the enquiry text without changing the original notes."""
    text = str(notes or "").strip()
    if not text:
        return {"lead_type": "Unclassified", "status": "failed", "error": "Notes are empty"}
    key = current_app.config.get("GROQ_API_KEY")
    if not key:
        return {"lead_type": "Unclassified", "status": "pending", "error": "AI classifier is not configured"}
    try:
        prompt = (
            "Classify this CRM enquiry into one short, useful lead type such as Course Enquiry, "
            "Internship Enquiry, Software Project, Marketing Service, Product Enquiry, Partnership, "
            "Support, or Other. Use only the enquiry text. Return only JSON with lead_type. "
            f"Enquiry: {text[:6000]}"
        )
        data = _groq_json(prompt, tenant_id, "lead_type_classification")
        value = str(data.get("lead_type") or "").strip()[:120]
        if not value:
            raise ValueError("Classifier returned an empty lead type")
        return {"lead_type": value, "status": "classified", "error": None}
    except Exception as exc:
        current_app.logger.warning("Lead type classification failed: %s", exc)
        return {"lead_type": "Unclassified", "status": "failed", "error": "Classification failed; retry is available"}


def summarize_communication(recipient, messages, channel="Mixed"):
    transcript = "\n".join([
        f"{m.sent_at.isoformat() if m.sent_at else ''} {m.channel} {m.status}: {m.message_body}"
        for m in messages
    ])
    fallback = fallback_summary(recipient, messages, channel)
    key = current_app.config.get("GROQ_API_KEY")
    model = "llama3-8b-8192"
    if key and transcript:
        try:
            from groq import Groq
            client = Groq(api_key=key)
            prompt = (
                "Summarize this CRM communication thread. Return only JSON with summary_text, key_points, sentiment, next_action. "
                "Keep it useful for a salesperson.\n\n"
                f"Recipient: {recipient.name}\nChannel: {channel}\nTranscript:\n{transcript[:6000]}"
            )
            chat = client.chat.completions.create(
                model=model,
                messages=[{"role": "user", "content": prompt}],
                temperature=0.2,
            )
            record_usage(
                getattr(recipient, "tenant_id", None), "ai", "communication_summary",
                external_id=getattr(chat, "id", None), metadata={"model": model},
            )
            data = json.loads(chat.choices[0].message.content)
            return {
                "summary_text": data.get("summary_text", fallback["summary_text"]),
                "key_points": data.get("key_points", fallback["key_points"]),
                "sentiment": data.get("sentiment", fallback["sentiment"]),
                "next_action": data.get("next_action", fallback["next_action"]),
                "model": model,
            }
        except Exception:
            return fallback
    return fallback


def fallback_summary(recipient, messages, channel):
    count = len(messages)
    latest = messages[0].message_body if messages else "No messages available."
    failed = len([m for m in messages if m.status == "failed"])
    sent = len([m for m in messages if m.status == "sent"])
    sentiment = "positive" if sent and not failed else "needs_attention" if failed else "neutral"
    return {
        "summary_text": f"{recipient.name} has {count} recorded {channel} communication item(s). Latest: {latest[:220]}",
        "key_points": f"Sent: {sent}; Failed: {failed}; Last reviewed: {datetime.utcnow().strftime('%Y-%m-%d %H:%M')}",
        "sentiment": sentiment,
        "next_action": "Review the latest message and follow up with a clear next step.",
        "model": "deterministic-fallback",
    }


def generate_followup_message(lead, context, settings, variation_index=0, template_body=None):
    configured_model = settings.ai_followup_llm_model
    if configured_model in {None, "", "llama3-8b-8192"}:
        configured_model = current_app.config.get("GROQ_MODEL")
    model = configured_model or "llama-3.3-70b-versatile"
    latest_notes = (lead.notes or "No new notes recorded").strip()
    approved_template = " ".join(str(template_body or "").split())
    template_instruction = (
        f"Approved admin template (source of truth): {approved_template}\n"
        "Keep the same intent and call to action. Personalize wording only from the supplied lead fields. "
        if approved_template else ""
    )
    prompt = (
        "You are an enterprise CRM follow-up assistant for Digidara Technologies. "
        "Generate one natural, personalized, customer-safe follow-up message in 2 to 3 short lines. "
        "The latest CRM notes are the primary context: reflect their newest actionable detail and requested timing, "
        "but never expose internal scoring, private staff commentary, or the phrase 'CRM notes'. "
        "Compare against Previous AI follow-ups in the context and use a different opening, wording, and call to action. "
        "Do not repeat or closely paraphrase a previous message. Do not invent facts not present in the lead or context. "
        "Be professional, concise, context-aware, and suggest the next logical step. "
        "Return only the message text.\n\n"
        f"{template_instruction}"
        f"Lead: {lead.name}\n"
        f"Temperature: {lead.tag}\n"
        f"Stage: {lead.status}\n"
        f"Source: {lead.source}\n"
        f"Interest/service: {lead.service}\n"
        f"Lead score: {lead.ai_score}\n"
        f"AI reason: {lead.ai_reason}\n"
        f"Assigned salesperson: {lead.assigned_user.name if lead.assigned_user else 'Unassigned'}\n"
        f"Latest CRM notes (highest priority): {latest_notes}\n"
        f"Variation number: {int(variation_index) + 1}\n"
        f"Context:\n{context}"
    )
    key = current_app.config.get("GROQ_API_KEY")
    if key:
        try:
            from groq import Groq
            client = Groq(api_key=key, timeout=30.0)
            chat = client.chat.completions.create(
                model=model,
                messages=[{"role": "user", "content": prompt}],
                temperature=0.7,
            )
            record_usage(
                getattr(lead, "tenant_id", None), "ai", "followup_generation", external_id=getattr(chat, "id", None),
                metadata={"model": model},
            )
            text = chat.choices[0].message.content.strip()
            return {"message": text, "prompt": prompt, "model": model, "status": "success", "error": None}
        except Exception as exc:
            return {"message": approved_template or fallback_followup(lead, variation_index), "prompt": prompt, "model": model, "status": "fallback", "error": str(exc)}
    return {"message": approved_template or fallback_followup(lead, variation_index), "prompt": prompt, "model": "deterministic-fallback", "status": "fallback", "error": None}


def fallback_followup(lead, variation_index=0):
    interest = lead.course_name or lead.internship_name or lead.business_requirement or lead.service
    note = " ".join((lead.notes or "").split())[:240]
    note_sentence = f" I noted that {note.rstrip('.')}." if note else ""
    variants = [
        ("Hi", f"I’m following up about {interest}.", "Would you like me to help with the next step?"),
        ("Hello", f"I wanted to reconnect regarding {interest}.", "Please share a convenient time and I’ll assist you."),
        ("Hi", f"Just checking in on your interest in {interest}.", "I can clarify the details or next steps whenever you’re ready."),
        ("Hello", f"I’m reaching out with a quick follow-up on {interest}.", "Let me know how you would like to proceed."),
    ]
    greeting, opening, action = variants[int(variation_index) % len(variants)]
    return f"{greeting} {lead.name}, {opening}{note_sentence} {action}".strip()
