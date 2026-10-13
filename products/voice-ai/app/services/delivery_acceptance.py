"""Only an explicit per-event receipt acknowledges delivery."""
import re


def acceptance(response, event_id: str) -> tuple[str, str | None, dict]:
    try:
        data = response.json()
    except (ValueError, TypeError):
        return "failed", "Receiver returned no acceptance receipt", {}
    results = data.get("results") if isinstance(data, dict) else None
    matches = [r for r in results if isinstance(r, dict) and r.get("event_id") == event_id] if isinstance(results, list) else []
    if len(matches) != 1 or matches[0].get("status") not in {"accepted", "skipped", "failed"}:
        return "failed", "Receiver returned no matching acceptance receipt", {}
    result = matches[0]
    status = result["status"]
    if status == "accepted" and not 200 <= response.status_code < 300:
        return "failed", f"HTTP {response.status_code}", {}
    reason = str(result.get("reason") or "Receiver did not accept event")
    # Reasons are contract fields, never raw response bodies. Strip any embedded URL.
    reason = re.sub(r"https?://[^\s]+", "[URL redacted]", reason)[:200]
    return status, None if status == "accepted" else reason, result
