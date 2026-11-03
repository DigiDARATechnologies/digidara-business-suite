"""Pricing constants -- kept import-free so models.py can use them.

Final Automation pricing (Oct 2026). Prices are in paise (1 INR = 100 paise),
which is what Razorpay expects, and exclude GST.

- Monthly plans give AI tokens, workspace document capacity and selectable
  platforms. Website chat consumes a slot in Starter, Pro and Flex. Social
  includes the three social platforms only; Premium includes all four.
- Extra social channels are a paid add-on (EXTRA_CHANNEL_PAISE per month each).
- Token packs are one-time top-ups held in tenants.token_balance; they never
  expire and are used only after the month's plan tokens run out.
- Measured cost on gpt-4.1-mini (98% input / 2% output): about Rs 38 per 1M
  tokens including fees. At full use: Starter ~75% margin, Pro ~67%,
  Premium ~47%.
"""

TRIAL_DAYS = 14
# Plan tokens for the 14-day trial (Pro limits).
TRIAL_PLAN_TOKENS = 600_000
# New tenants start with no pack tokens; the trial is TRIAL_PLAN_TOKENS instead.
TRIAL_TOKENS = 0

SOCIAL_CHANNELS = ("whatsapp", "instagram", "messenger")
EXTRA_CHANNEL_PAISE = 19_900

# One-time token packs, priced above the plans' per-token rate so a plan
# stays the better deal for regular use.
PACKS: list[dict] = [
    {"id": "tokens_2m", "label": "2M tokens", "tokens": 2_000_000, "amount_paise": 39_900},
    {"id": "tokens_10m", "label": "10M tokens", "tokens": 10_000_000, "amount_paise": 179_900, "popular": True},
    {"id": "tokens_40m", "label": "40M tokens", "tokens": 40_000_000, "amount_paise": 599_900},
]

PLANS: list[dict] = [
    {"code": "starter", "label": "Starter", "amount_paise": 49_900, "tokens": 3_000_000,
     "social_channels": 1, "channel_limit": 1, "allowed_channels": ["website", "whatsapp", "instagram", "messenger"], "documents": 5, "popular": False},
    {"code": "pro", "label": "Pro", "amount_paise": 149_900, "tokens": 12_000_000,
     "social_channels": 2, "channel_limit": 2, "allowed_channels": ["website", "whatsapp", "instagram", "messenger"], "documents": 10, "popular": True},
    {"code": "social", "label": "Social", "amount_paise": 199_900, "tokens": 20_000_000,
     "social_channels": 3, "channel_limit": 3, "allowed_channels": ["whatsapp", "instagram", "messenger"], "documents": 25, "popular": False},
    {"code": "flex", "label": "Flex", "amount_paise": 199_900, "tokens": 20_000_000,
     "social_channels": 3, "channel_limit": 3, "allowed_channels": ["website", "whatsapp", "instagram", "messenger"], "documents": 25, "popular": False},
    {"code": "premium", "label": "Premium", "amount_paise": 299_900, "tokens": 40_000_000,
     "social_channels": 4, "channel_limit": 4, "allowed_channels": ["website", "whatsapp", "instagram", "messenger"], "documents": None, "popular": False},
]

# Workspaces we run ourselves: no token, channel or document limits.
LEGACY_PLAN = {"code": "legacy", "label": "Unlimited", "amount_paise": 0, "tokens": None,
               "social_channels": None, "documents": None, "popular": False}


def get_plan(code: str) -> dict | None:
    return next((p for p in PLANS if p["code"] == code), None)


def get_pack(pack_id: str) -> dict | None:
    return next((p for p in PACKS if p["id"] == pack_id), None)
