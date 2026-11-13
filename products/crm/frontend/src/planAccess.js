const PAGE_ENTITLEMENTS = {
  ai_chat: "ai.assistant",
  ai_followups: "ai.followups",
  workflows: "workflows.basic",
  campaigns: "campaigns.manage",
};

const NEXT_PLAN = {
  starter: "growth",
  growth: "pro",
  pro: "business",
};

const PLAN_NAMES = {
  starter: "Starter",
  growth: "Growth",
  pro: "Pro",
  business: "Business",
  premium: "Legacy Premium",
};

const LEGACY_LIMIT_ALIASES = {
  "campaigns.manage": "campaigns",
  "ai.lead_scoring": "ai_scoring",
  "ai.followups": "ai_followups",
  "ai.assistant": "ai_chat",
  "employees.custom_roles": "custom_roles",
  "integrations.voice_ai": "voice_webhooks",
  "workflows.basic": "workflows",
};

export function nextPlanCode(subscription) {
  if (!subscription || subscription.status === "exempt") return null;
  return NEXT_PLAN[subscription.plan_code] || null;
}

export function planName(code) {
  return PLAN_NAMES[code] || "CRM";
}

export function pageRequiresPlan(page) {
  return Boolean(PAGE_ENTITLEMENTS[page]);
}

export function planAllowsPage(subscription, page) {
  const entitlement = PAGE_ENTITLEMENTS[page];
  if (!entitlement) return true;
  return planAllowsFeature(subscription, entitlement);
}

export function planAllowsFeature(subscription, entitlement) {
  if (!subscription || subscription.read_only) return false;
  if (Array.isArray(subscription.features)) return subscription.features.includes(entitlement);
  const legacyKey = LEGACY_LIMIT_ALIASES[entitlement] || entitlement;
  if (!subscription.limits || !Object.prototype.hasOwnProperty.call(subscription.limits, legacyKey)) return false;
  const value = subscription.limits?.[legacyKey];
  return value === true || value === null || (typeof value === "number" && value > 0);
}
