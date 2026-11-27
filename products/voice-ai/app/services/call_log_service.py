import datetime
import json
import os
from typing import List, Optional, Dict, Any

def verified_lead_rating(analysis, transcript, score, qualification):
    """Require verbatim customer commitment evidence before accepting hot."""
    evidence = str(analysis.get("commitment_evidence") or "").strip()
    customer_words = " ".join(
        line.split(":", 1)[1].strip() for line in transcript.splitlines()
        if line.lower().startswith(("user:", "customer:"))
    )
    if not evidence or evidence.casefold() not in customer_words.casefold():
        if score is not None:
            score = min(int(score), 79)
        if qualification == "hot":
            qualification = "warm" if (score or 0) >= 50 else "cold"
    return score, qualification


LEAD_TIERS = ("hot", "warm", "cold")


def customer_spoke(transcript: str) -> bool:
    """True when the transcript holds at least one non-empty customer turn."""
    for line in (transcript or "").splitlines():
        speaker, sep, text = line.partition(":")
        if sep and speaker.strip().lower() in ("user", "customer") and text.strip():
            return True
    return False


def three_tier_lead(qualification, score, transcript, lead_status=None) -> str:
    """Rate every call where the customer spoke as hot, warm or cold.

    Nov 2026: Call History showed "Unqualified" for customers who talked
    (the analysis prompt had a fourth 0-19 tier, and the call_logs column
    defaults to 'unqualified' when the analysis is skipped or fails). Only a
    call with no customer words keeps 'unqualified', which the UI shows as
    no rating rather than a lead tier.
    """
    tier = str(qualification or "").strip().lower()
    if tier in LEAD_TIERS:
        return tier
    if not customer_spoke(transcript):
        return "unqualified"
    try:
        value = int(score) if score is not None else None
    except (TypeError, ValueError):
        value = None
    if value is None:
        return "warm" if lead_status == "interested" else "cold"
    if value >= 80:
        return "hot"
    if value >= 50:
        return "warm"
    return "cold"


def row_to_dict(row: Any) -> Dict[str, Any]:
    """Helper to convert a row object to a standard Python dictionary."""
    if not row:
        return {}
    d = dict(row)
    for key, val in d.items():
        if isinstance(val, (datetime.datetime, datetime.date)):
            d[key] = val.strftime("%Y-%m-%d %H:%M:%S")
    return d

def create_call_log(
    conn: Any,
    tenant_id: int,
    customer_id: int,
    campaign_id: int,
    call_sid: str,
    status: str,
    sheet_url: Optional[str] = None,
    sheet_row: Optional[int] = None,
    call_path: str = "openai_realtime",
    tts_provider: str = "openai",
    provider: str = "plivo",
    provider_request_id: Optional[str] = None,
    provider_call_id: Optional[str] = None,
    correlation_id: Optional[str] = None,
    provider_metadata: Optional[Dict[str, Any]] = None,
    failure_reason: Optional[str] = None,
) -> Dict[str, Any]:
    """Insert a call log, defaulting to the unified OpenAI Realtime path."""
    cursor = conn.cursor()
    cursor.execute(
        """INSERT INTO call_logs (tenant_id,customer_id,campaign_id,call_sid,status,call_status,
           sheet_url, sheet_row, call_path, tts_provider, language, provider,
           provider_request_id, provider_call_id, correlation_id, provider_metadata,
           failure_reason)
           VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,
             COALESCE((SELECT NULLIF(LOWER(language),'') FROM customers WHERE id=%s AND tenant_id=%s),'english'),
             %s,%s,%s,%s,%s,%s)""",
        (
            tenant_id, customer_id, campaign_id, call_sid, status, status,
            sheet_url, sheet_row, call_path, tts_provider, customer_id, tenant_id,
            provider, provider_request_id,
            provider_call_id, correlation_id,
            json.dumps(provider_metadata or {}, ensure_ascii=False), failure_reason,
        )
    )
    new_id = cursor.lastrowid
    # Snapshot the tenant's retention window at call creation. Changing the
    # policy later affects future calls; an admin can explicitly re-evaluate
    # existing records through the retention workflow.
    cursor.execute(
        """UPDATE call_logs l JOIN tenants t ON t.id=l.tenant_id
           SET l.recording_retention_until=DATE_ADD(l.created_at, INTERVAL t.data_retention_days DAY)
           WHERE l.id=%s AND l.tenant_id=%s""",
        (new_id, tenant_id),
    )
    conn.commit()
    return get_call_log_by_id(conn, new_id, tenant_id)

def get_call_log_by_id(
    conn: Any, log_id: int, tenant_id: int,
) -> Optional[Dict[str, Any]]:
    """Retrieves a single call log by its database ID."""
    cursor = conn.cursor()
    cursor.execute(
        "SELECT * FROM call_logs WHERE id = %s AND tenant_id = %s",
        (log_id, tenant_id)
    )
    row = cursor.fetchone()
    if row:
        return row_to_dict(row)
    return None


def get_call_log_by_sid(conn: Any, call_sid: str) -> Optional[Dict[str, Any]]:
    """Compatibility lookup across neutral IDs and the historical call_sid."""
    cursor = conn.cursor()
    cursor.execute(
        """SELECT * FROM call_logs
           WHERE provider_call_id=%s OR provider_request_id=%s OR call_sid=%s
           ORDER BY id DESC LIMIT 1""",
        (call_sid, call_sid, call_sid)
    )
    row = cursor.fetchone()
    if row:
        return row_to_dict(row)
    return None


def find_active_call(
    conn: Any, customer_id: int, campaign_id: int, tenant_id: int,
) -> Optional[Dict[str, Any]]:
    cursor = conn.cursor()
    cursor.execute(
        """SELECT * FROM call_logs
           WHERE customer_id=%s AND campaign_id=%s AND tenant_id=%s
             AND COALESCE(call_status,status) IN
                 ('queued','initiated','ringing','answered','in-progress','ongoing')
             AND created_at > NOW() - INTERVAL 2 HOUR
           ORDER BY id DESC LIMIT 1""",
        (customer_id, campaign_id, tenant_id),
    )
    row = cursor.fetchone()
    return row_to_dict(row) if row else None


def bind_provider_call(
    conn: Any, correlation_id: str, call_id: str, provider_status: Optional[str] = None,
) -> Optional[Dict[str, Any]]:
    cursor = conn.cursor()
    cursor.execute(
        """UPDATE call_logs SET provider_call_id=%s, call_sid=%s,
           provider_status=CASE WHEN status IN ('completed','busy','no-answer','canceled','failed') THEN status ELSE COALESCE(%s,provider_status) END
           WHERE correlation_id=%s""",
        (call_id, call_id, provider_status, correlation_id),
    )
    conn.commit()
    cursor.execute("SELECT * FROM call_logs WHERE correlation_id=%s", (correlation_id,))
    row = cursor.fetchone()
    return row_to_dict(row) if row else None


def update_selected_language(
    conn: Any,
    call_log_id: int,
    tenant_id: int,
    customer_id: int,
    language: str,
) -> None:
    """Persist a signed DTMF language choice on both call and customer."""
    if language not in {"english", "tamil"}:
        raise ValueError("Unsupported call language")
    cursor = conn.cursor()
    cursor.execute(
        "UPDATE customers SET language=%s WHERE id=%s AND tenant_id=%s",
        (language, customer_id, tenant_id),
    )
    cursor.execute(
        """UPDATE call_logs SET language=%s
           WHERE id=%s AND customer_id=%s AND tenant_id=%s""",
        (language, call_log_id, customer_id, tenant_id),
    )
    conn.commit()

def get_all_call_logs(
    conn: Any, tenant_id: int, skip: int = 0, limit: int = 100,
    customer_id: Optional[int] = None,
) -> List[Dict[str, Any]]:
    """Retrieves a list of call logs with pagination, optionally for one customer.

    BUG-004/012: a customer's history used to be found by filtering the newest
    100 call logs in the browser, so anything older silently disappeared."""
    cursor = conn.cursor()
    if customer_id is not None:
        cursor.execute(
            "SELECT * FROM call_logs WHERE tenant_id=%s AND customer_id=%s "
            "ORDER BY id DESC LIMIT %s OFFSET %s",
            (tenant_id, customer_id, limit, skip)
        )
    else:
        cursor.execute(
            "SELECT * FROM call_logs WHERE tenant_id=%s "
            "ORDER BY id DESC LIMIT %s OFFSET %s",
            (tenant_id, limit, skip)
        )
    rows = cursor.fetchall()
    return [row_to_dict(row) for row in rows]

def update_call_log_status(conn: Any, call_sid: str, status: str) -> Optional[Dict[str, Any]]:
    """Updates the status of a call log matching call_sid."""
    cursor = conn.cursor()
    cursor.execute(
        """UPDATE call_logs SET status=%s,call_status=%s,
           started_at=COALESCE(started_at,IF(%s IN ('initiated','queued','ringing','in-progress'),NOW(),NULL)),
           answered_at=COALESCE(answered_at,IF(%s IN ('answered','in-progress'),NOW(),NULL)),
           provider_status=%s
           WHERE (provider_call_id=%s OR provider_request_id=%s OR call_sid=%s)
           AND (status NOT IN ('completed','busy','no-answer','canceled','failed')
                OR %s IN ('completed','busy','no-answer','canceled','failed'))""",
        (status, status, status.lower(), status.lower(), status, call_sid, call_sid, call_sid, status.lower())
    )
    conn.commit()
    
    # Retrieve and return the updated log
    cursor.execute(
        """SELECT * FROM call_logs WHERE provider_call_id=%s
           OR provider_request_id=%s OR call_sid=%s ORDER BY id DESC LIMIT 1""",
        (call_sid, call_sid, call_sid),
    )
    row = cursor.fetchone()
    updated_log = row_to_dict(row) if row else None
    
    if updated_log and updated_log.get("sheet_url") and updated_log.get("sheet_row"):
        try:
            from app.services import google_sheets_service
            import threading
            
            clean_status = status.lower()
            if clean_status == "in-progress":
                display_status = "ongoing"
            elif clean_status in ["queued", "initiated", "ringing"]:
                display_status = "ongoing"
            else:
                display_status = clean_status
                
            feedback_data = {"status": display_status}
            from app.services import bulk_upload_service

            def push_status(url, row, data, tenant):
                try:
                    if bulk_upload_service.is_upload_reference(url):
                        bulk_upload_service.update_feedback(url, row, data, tenant_id=tenant)
                    else:
                        google_sheets_service.update_sheet_feedback(url, row, data, tenant_id=tenant)
                except Exception as exc:
                    print(f"[call_log] sheet status update failed: {type(exc).__name__}")

            threading.Thread(
                target=push_status,
                args=(updated_log["sheet_url"], int(updated_log["sheet_row"]), feedback_data,
                      updated_log.get("tenant_id")),
                daemon=True
            ).start()
        except Exception as sheet_err:
            print("Failed to trigger Google Sheets status update thread:", sheet_err)
            
    return updated_log

def finalize_call_log(
    conn: Any,
    call_sid: str,
    status: str,
    duration: int,
    transcript: Optional[str] = None,
    customer_id: Optional[int] = None,
) -> Optional[Dict[str, Any]]:
    """Updates status, duration, transcript, and summary when a call finishes."""
    from app.services import groq_service
    from app.services.call_summary import build_call_summary, parse_analysis_response

    cursor = conn.cursor()
    # Get the existing call log to find customer_id and created_at
    cursor.execute("SELECT * FROM call_logs WHERE call_sid = %s", (call_sid,))
    log = cursor.fetchone()
    if not log:
        return None
    
    customer_id = customer_id or log["customer_id"]
    created_at = log["created_at"]

    if transcript is None and log.get("transcript"):
        transcript = log.get("transcript")
    elif transcript is None:
        # Retrieve conversation history since the call started
        cursor.execute(
            "SELECT cv.speaker, cv.message FROM conversations cv JOIN customers cu ON cu.id=cv.customer_id WHERE cv.customer_id=%s AND cu.tenant_id=%s AND cv.timestamp >= %s AND (cv.call_sid=%s OR cv.call_sid IS NULL) ORDER BY cv.id ASC",
            (customer_id, log["tenant_id"], created_at, call_sid)
        )
        conversations = cursor.fetchall()

        transcript = ""
        for c in conversations:
            transcript += f"{c['speaker']}: {c['message']}\n"
        
    summary = (log.get("summary") or "").strip()
    quick_summary = (log.get("quick_summary") or "").strip()
    # Default to whatever is already stored, not a blank sentinel — when the
    # Groq analysis below is skipped (summary already reusable), these must
    # not be wiped back to "unset" on a second finalize_call_log call for the
    # same call_sid (e.g. a duplicate provider completion callback).
    followup_date = log.get("followup_date")
    joining_date = log.get("joining_date")
    reminder_consent = log.get("reminder_consent") or "not_asked"
    reminder_call_date = log.get("reminder_call_date")
    lead_score = log.get("lead_score")
    lead_status = log.get("lead_status")
    qualification = log.get("qualification") or "unqualified"
    failure_reason = log.get("failure_reason")
    followup_required = bool(log.get("followup_required"))

    analysis_dict: Dict[str, Any] = {
        "summary": summary,
        "quick_summary": quick_summary,
    }
    summary_is_reusable = bool(
        summary and quick_summary and summary != "Summary generation failed."
    )
    already_finalized = bool(
        summary_is_reusable
        and str(log.get("call_status") or log.get("status") or "").lower()
        in {"completed", "busy", "no-answer", "canceled", "failed"}
    )
    if transcript and not summary_is_reusable:
        try:
            call_reference = log.get("created_at")
            if isinstance(call_reference, str):
                call_reference = datetime.datetime.fromisoformat(call_reference)
            call_date = call_reference.date() if isinstance(call_reference, datetime.datetime) else call_reference
            analysis_json = groq_service.analyze_conversation(transcript, call_date=call_date)
            from app.services import gemini_engine
            provider_name = (
                "google" if gemini_engine.gemini_text_key()
                else "groq" if groq_service.client is not None
                else "openai" if (os.getenv("OPENAI_API_KEY") or "").strip()
                else None
            )
            if provider_name:
                from app.services.shared_usage_service import record_shared_service_usage
                record_shared_service_usage(
                    conn, tenant_id=int(log["tenant_id"]), provider=provider_name,
                    service="post_call_analysis", operation="analyze_transcript",
                    quantity=1, unit="request", resource_type="call_log",
                    resource_id=str(log["id"]),
                )
            analysis_dict = parse_analysis_response(analysis_json)
            raw_followup_date = analysis_dict.get("followup_date", "N/A")
            raw_joining_date = analysis_dict.get("joining_date", "N/A")
            reminder_consent = analysis_dict.get("reminder_consent", "not_asked")
            lead_score = analysis_dict.get("lead_score", lead_score)
            lead_status = analysis_dict.get("lead_status") or analysis_dict.get("status") or lead_status
            qualification = analysis_dict.get("qualification") or qualification
            lead_score, qualification = verified_lead_rating(analysis_dict, transcript or "", lead_score, qualification)

            # DATE columns need a real date or NULL — never the literal "N/A"
            # sentinel string the LLM is instructed to return.
            joining_date = None
            reminder_call_date = None
            if raw_joining_date and raw_joining_date != "N/A":
                try:
                    jd = datetime.date.fromisoformat(raw_joining_date)
                    joining_date = jd.isoformat()
                    reminder_call_date = (jd - datetime.timedelta(days=1)).isoformat()
                except Exception:
                    pass

            followup_date = None
            if raw_followup_date and raw_followup_date != "N/A":
                try:
                    followup_date = datetime.date.fromisoformat(raw_followup_date).isoformat()
                except Exception:
                    pass

            # The mid-call regex-based callback detector only catches a
            # handful of fixed phrases (see is_callback_intent) and can miss
            # natural phrasing like "set me a callback for Sunday" — the
            # post-call transcript analysis above is a second, more reliable
            # chance to catch it, so a real follow-up must not go untracked
            # just because the live detector missed it.
            if lead_status == "callback_requested" or followup_date:
                followup_required = True
        except Exception as e:
            print("Failed to generate summary:", e)

    from app.services.followup_details import validate_followup_details
    callback_reference = log.get("created_at")
    if isinstance(callback_reference, str):
        try: callback_reference = datetime.datetime.fromisoformat(callback_reference)
        except ValueError: callback_reference = None
    callback_details = validate_followup_details(analysis_dict, now=callback_reference)
    if analysis_dict.get("callback_requested") is False:
        followup_required = False
        followup_date = None
    if callback_details["status"] == "requested":
        followup_required = True
        followup_date = callback_details["date"]
        cursor.execute(
            "UPDATE call_logs SET followup_time=%s,followup_timezone=%s,followup_status=%s WHERE id=%s AND tenant_id=%s",
            (callback_details["time"],callback_details["timezone"],"requested",log["id"],log["tenant_id"]),
        )
    summary, quick_summary = build_call_summary(
        analysis_dict, transcript or "", status, failure_reason,
        reference_date=callback_reference.date() if isinstance(callback_reference, datetime.datetime) else callback_reference,
    )
    if callback_details["status"] == "requested":
        callback_label = "Callback requested (not a booked appointment)"
        when = " ".join(x for x in (callback_details["date"],callback_details["time"],callback_details["timezone"] if callback_details["date"] else None) if x)
        summary += "\n" + callback_label + (": " + when if when else "; time not confirmed.")
    # Calendar booking is a durable Voice-owned outcome. Preserve it alongside
    # (rather than instead of) the generated call summary during finalization.
    cursor.execute(
        """SELECT id,start_time,end_time,timezone,purpose FROM appointments
           WHERE call_log_id=%s AND status='confirmed' ORDER BY id""",
        (log["id"],),
    )
    confirmed_appointments = cursor.fetchall()
    if confirmed_appointments:
        appointment_lines = [
            "Appointment confirmed: "
            f"{item['start_time']}–{item['end_time']} {item['timezone']}"
            + (f" ({item['purpose']})" if item.get("purpose") else "")
            for item in confirmed_appointments
        ]
        summary = "\n".join(part for part in [summary, *appointment_lines] if part)

    qualification = three_tier_lead(qualification, lead_score, transcript or "", lead_status)

    cursor.execute(
        """UPDATE call_logs
           SET status = %s, call_status = %s, duration = GREATEST(COALESCE(duration,0),%s),
               transcript = %s, summary = %s, quick_summary = %s,
               lead_score = %s, lead_status = %s, qualification = %s,
               followup_required = %s, followup_date = %s, joining_date = %s,
               reminder_consent = %s, reminder_call_date = %s,
               provider_status=CASE WHEN status IN ('completed','busy','no-answer','canceled','failed') THEN status ELSE provider_status END,
               completed_at=CASE WHEN %s IN ('completed','busy','no-answer','canceled','failed') THEN NOW() ELSE completed_at END
           WHERE call_sid = %s AND tenant_id = %s""",
        (status, status, duration, transcript, summary, quick_summary,
         lead_score, lead_status, qualification,
         followup_required, followup_date, joining_date,
         reminder_consent, reminder_call_date,
         status.lower(), call_sid, log["tenant_id"])
    )
    conn.commit()

    cursor.execute("SELECT * FROM call_logs WHERE call_sid = %s", (call_sid,))
    row = cursor.fetchone()
    updated_log = row_to_dict(row) if row else None

    # Realtime finalization and Twilio's completed callback can both arrive.
    # The second event may update authoritative duration/status above, but must
    # not re-run sheet queues, lead extraction, or replace the accepted summary.
    if already_finalized:
        return updated_log

    if updated_log and updated_log.get("sheet_url") and updated_log.get("sheet_row"):
        try:
            feedback_data = {
                "status": updated_log.get("status") or updated_log.get("call_status") or "",
                "duration": str(updated_log.get("duration") or 0),
                "summary": updated_log.get("summary") or "",
                "transcript": updated_log.get("transcript") or "",
                "conversation": transcript,
                "followup_date": followup_date,
                "joining_date": joining_date,
                "reminder_consent": reminder_consent,
                "reminder_call_date": reminder_call_date,
            }
            import threading
            threading.Thread(
                target=update_feedback_and_trigger_next,
                args=(
                    updated_log["sheet_url"],
                    int(updated_log["sheet_row"]),
                    feedback_data,
                    int(updated_log["campaign_id"]),
                    int(updated_log["tenant_id"]),
                ),
                daemon=True
            ).start()
        except Exception as sheet_err:
            print("Failed to trigger Google Sheets update and queue thread:", sheet_err)

    # --- Lead extraction: pull structured fields (phone, company, requirement,
    # budget, timeline) + a 0-100 score from the transcript using a dedicated
    # LLM pass, then update structured customer memory for continuity.
    if transcript and status in ("completed", "busy", "no-answer"):
        try:
            from app.services.lead_extraction_service import extract_lead_fields
            from app.services.memory_service import extract_questions_from_transcript, upsert_memory

            lead_fields = extract_lead_fields(transcript)

            # Use qualification from the call analysis above (already computed)
            # rather than re-computing from lead_fields to keep them in sync
            effective_qualification = qualification if qualification != "unqualified" else lead_fields.get("qualification", "unqualified")
            effective_score = lead_score if lead_score is not None else lead_fields.get("lead_score", 0)

            # Call 490 (16 Nov 2026): the summary pass failed, so the call kept
            # lead_score NULL / "unqualified" although this pass rated it warm.
            # Nov 2026: this used to require a stated "requirement" too, so a
            # customer who talked but named no product stayed "unqualified"
            # with no score. Any successful rating of the transcript now fills
            # the gap; the failure default (score 0) still never does.
            if lead_score is None and lead_fields.get("extracted"):
                try:
                    extracted_score = int(lead_fields.get("lead_score") or 0)
                    extracted_tier = three_tier_lead(lead_fields.get("qualification"), extracted_score, transcript)
                    cursor.execute(
                        "UPDATE call_logs SET lead_score=%s, qualification=%s WHERE id=%s AND lead_score IS NULL",
                        (extracted_score, extracted_tier, log["id"]),
                    )
                    conn.commit()
                    effective_score, effective_qualification = extracted_score, extracted_tier
                except Exception as db_err:
                    print(f"[finalize_call_log] Failed to copy extracted lead score: {db_err}")

            try:
                # Finalisation can run twice for one call (hangup + stream end);
                # keep one row per call, the latest.
                cursor.execute("DELETE FROM lead_qualifications WHERE call_log_id=%s", (log["id"],))
                cursor.execute("""
                    INSERT INTO lead_qualifications
                      (call_log_id, customer_id, extracted_name, extracted_phone,
                       company, requirement, budget, timeline, lead_score, qualification)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                """, (
                    log["id"],
                    customer_id,
                    lead_fields.get("name"),
                    lead_fields.get("phone"),
                    lead_fields.get("company"),
                    lead_fields.get("requirement"),
                    lead_fields.get("budget"),
                    lead_fields.get("timeline"),
                    effective_score,
                    effective_qualification,
                ))
                conn.commit()
            except Exception as db_err:
                print(f"[finalize_call_log] Failed to save lead_qualifications row: {db_err}")

            new_questions = extract_questions_from_transcript(transcript)
            upsert_memory(
                conn,
                customer_id=customer_id,
                name=lead_fields.get("name"),
                intent=lead_fields.get("requirement"),
                new_questions=new_questions,
                lead_status=effective_qualification,
                summary=quick_summary or summary or None,
            )
        except Exception as lead_err:
            print(f"[finalize_call_log] Lead extraction / memory update failed: {lead_err}")

    # Enqueue locally only -- this never sends anything to CRM by itself.
    # Delivery is manual-trigger-only: CRM's "Sync Voice AI" button calls
    # POST /integrations/crm/sync (app/api/integrations.py), which is
    # the only thing that calls crm_outbox_service.deliver_pending. Do not
    # add an automatic delivery call here without checking this is still
    # wanted.
    #
    # Every completed call is a real conversation worth syncing as a CRM
    # lead, whether the caller rang in or the AI called them as part of a
    # campaign -- this used to be inbound-only (call_direction had no
    # tracked meaning yet when this was first written); outbound calls
    # were being silently dropped before ever reaching the outbox.
    if updated_log:
        try:
            from app.services import crm_outbox_service
            crm_outbox_service.enqueue_completed_call(conn, updated_log)
        except Exception as crm_err:
            print(f"[finalize_call_log] CRM outbox enqueue failed: {type(crm_err).__name__}")
        # Outgoing webhook (only when the workspace switched automatic sending
        # on). Runs in its own thread + connection so a slow receiver never
        # delays call finalization. DigiDARA CRM delivery stays manual.
        _send_webhook_in_background(updated_log)

    return updated_log



def update_feedback_and_trigger_next(
    sheet_url: str, row_number: int, feedback_data: Dict[str, Any],
    campaign_id: int, tenant_id: int,
) -> None:
    """
    Updates the feedback for the completed call in Google Sheets,
    and then triggers the next queued call from the same sheet.
    """
    from app.services import bulk_upload_service, google_sheets_service, telephony_service
    try:
        if bulk_upload_service.is_upload_reference(sheet_url):
            bulk_upload_service.update_feedback(sheet_url, row_number, feedback_data, tenant_id=tenant_id)
        else:
            google_sheets_service.update_sheet_feedback(
                sheet_url, row_number, feedback_data, tenant_id=tenant_id,
            )
    except Exception as e:
        print(f"Error updating sheet feedback: {str(e)}")
        
    try:
        telephony_service.trigger_next_queued_call(
            sheet_url, campaign_id, tenant_id
        )
    except Exception as e:
        print(f"Error triggering next queued call: {str(e)}")


def _send_webhook_in_background(call_log: dict) -> None:
    import threading

    def run():
        try:
            from app.database.db import get_db_connection
            from app.services import webhook_service

            conn = get_db_connection()
            try:
                webhook_service.send_event_now(conn, int(call_log["tenant_id"]), f"voice.call.completed:{call_log['id']}")
            finally:
                conn.close()
        except Exception as err:
            print(f"[finalize_call_log] Webhook send failed: {type(err).__name__}")

    threading.Thread(target=run, daemon=True).start()
