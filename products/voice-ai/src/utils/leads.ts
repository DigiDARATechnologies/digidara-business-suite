import type { CallLog, Customer } from "../types";

export type LeadTier = "hot" | "warm" | "cold" | "unscored";

export interface DerivedLead {
  customer: Customer;
  latestCall: CallLog | null;
  callCount: number;
  leadScore: number | null;
  leadStatus: string | null;
  tier: LeadTier;
  lastContacted: string | null;
}

/**
 * Classifies a lead into hot/warm/cold/unscored using the AI-derived
 * lead_score (0-100) and lead_status string from the customer's most
 * recent call log. No new database table required — this is computed
 * client-side from existing customers + call_logs data.
 */
export function tierFromScore(score: number | null, status: string | null): LeadTier {
  if (score === null || score === undefined) {
    // Fall back to status-only classification if no numeric score exists yet.
    if (status === "interested") return "warm";
    if (status === "not_interested" || status === "no_answer") return "cold";
    return "unscored";
  }
  if (score >= 70) return "hot";
  if (score >= 40) return "warm";
  return "cold";
}

/** The customer actually talked on this call. The provider's hang-up callback
 *  can rewrite status after a real conversation (e.g. to "failed" when the
 *  hang-up cause mentions an error), so a rated call or a transcript with the
 *  customer's own words also counts -- not only status "completed". */
const IN_FLIGHT = new Set(["queued", "initiated", "ringing", "answered", "in-progress", "ongoing", "calling"]);

export function isConversation(call: CallLog): boolean {
  // A call still in progress has no rating yet; it must not replace the
  // customer's previous, already-scored conversation.
  if (IN_FLIGHT.has(String(call.call_status || call.status || "").toLowerCase())) return false;
  if (call.lead_score !== null && call.lead_score !== undefined) return true;
  if (call.qualification && call.qualification !== "unqualified") return true;
  if (/^\s*(user|customer)\s*:\s*\S/im.test(call.transcript || "")) return true;
  return call.status === "completed" && Number(call.duration || 0) > 0;
}

/** Hot / warm / cold for one call, or null when the customer never talked.
 *  Older calls were stored as "unqualified" (a fourth tier the analysis no
 *  longer uses); a real conversation among them is shown by its score, the
 *  same rule the backend now applies (80+ hot, 50+ warm, else cold). */
export function callLeadTier(call: CallLog): "hot" | "warm" | "cold" | null {
  const q = String(call.qualification || "").toLowerCase();
  if (q === "hot" || q === "warm" || q === "cold") return q;
  if (!isConversation(call)) return null;
  const score = call.lead_score;
  if (score === null || score === undefined) return call.lead_status === "interested" ? "warm" : "cold";
  if (score >= 80) return "hot";
  if (score >= 50) return "warm";
  return "cold";
}

export function buildLeads(customers: Customer[], callLogs: CallLog[]): DerivedLead[] {
  const callsByCustomer = new Map<number, CallLog[]>();
  callLogs.forEach((log) => {
    if (!log.customer_id) return;
    const list = callsByCustomer.get(log.customer_id) || [];
    list.push(log);
    callsByCustomer.set(log.customer_id, list);
  });

  return customers.map((customer) => {
    const calls = (callsByCustomer.get(customer.id) || []).sort((a, b) => {
      const ta = a.created_at ? new Date(a.created_at.replace(" ", "T")).getTime() : 0;
      const tb = b.created_at ? new Date(b.created_at.replace(" ", "T")).getTime() : 0;
      return tb - ta;
    });
    // Failed, busy, and zero-duration attempts are operational history, not
    // customer interactions. They must not assign a Cold Lead tier.
    const latestCall = calls.find(isConversation) || null;
    const leadScore = latestCall?.lead_score ?? null;
    const leadStatus = latestCall?.lead_status ?? null;

    // Prefer the qualification column (stored by finalize_call_log),
    // fall back to computing from lead_score if not available yet.
    let tier: LeadTier = "unscored";
    if (latestCall?.qualification && latestCall.qualification !== "unqualified") {
      tier = latestCall.qualification as LeadTier;
    } else if (latestCall?.qualification === "unqualified") {
      tier = "cold";
    } else {
      tier = tierFromScore(leadScore, leadStatus);
    }

    return {
      customer,
      latestCall,
      callCount: calls.length,
      leadScore,
      leadStatus,
      tier,
      lastContacted: latestCall?.created_at || null,
    };
  });
}

export const tierLabel: Record<LeadTier, string> = {
  hot: "Hot Lead",
  warm: "Warm Lead",
  cold: "Cold Lead",
  unscored: "Not Yet Scored",
};

export const tierTone: Record<LeadTier, "green" | "amber" | "red" | "gray"> = {
  hot: "green",
  warm: "amber",
  cold: "red",
  unscored: "gray",
};
