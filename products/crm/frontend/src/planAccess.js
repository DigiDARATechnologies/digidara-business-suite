const PAGE_ENTITLEMENTS = {
  ai_chat: "ai_chat",
  ai_followups: "ai_followups",
  workflows: "workflows",
  campaigns: "campaigns",
};

const NEXT_PLAN = {
  starter: "pro",
  pro: "premium",
};

const PLAN_NAMES = {
  starter: "Basic",
  pro: "Pro",
  premium: "Platinum",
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
  if (!subscription.limits || !Object.prototype.hasOwnProperty.call(subscription.limits, entitlement)) return false;
  const value = subscription.limits?.[entitlement];
  return value === true || value === null || (typeof value === "number" && value > 0);
}
