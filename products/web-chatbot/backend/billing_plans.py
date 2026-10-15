"""Pricing constants -- kept import-free so models.py can use them.

Automation is sold in AI replies, not tokens (revised pricing, Oct 2026).
Prices are in paise (1 INR = 100 paise), which is what Razorpay expects, and
exclude GST.

- Monthly plans give a number of AI replies that resets every calendar month,
  knowledge-document capacity, and a number of social channels (WhatsApp,
  Instagram, Messenger) on top of website chat, which is always included.
- Extra social channels are a paid add-on (EXTRA_CHANNEL_PAISE per month each).
- Reply packs are one-time top-ups; their replies never expire and are used
  only after the month's plan replies run out. tenants.token_balance holds
  these pack replies (the column name predates the switch from tokens).
- Measured cost: ~2,200 tokens per AI reply on gpt-4.1-mini, about Rs 0.08.
"""

TRIAL_DAYS = 14
TRIAL_REPLIES = 300
# New tenants no longer get a token grant; the trial is TRIAL_REPLIES instead.
TRIAL_TOKENS = 0
# Used once (migration 0038) to convert old token balances into pack replies.
TOKENS_PER_REPLY = 2_200

SOCIAL_CHANNELS = ("whatsapp", "instagram", "messenger")
EXTRA_CHANNEL_PAISE = 19_900

# One-time reply packs. Priced above the plans' per-reply rate so a plan stays
# the better deal for regular use.
PACKS: list[dict] = [
    {"id": "replies_1k", "label": "1,000 replies", "replies": 1_000, "amount_paise": 39_900},
    {"id": "replies_5k", "label": "5,000 replies", "replies": 5_000, "amount_paise": 179_900, "popular": True},
    {"id": "replies_20k", "label": "20,000 replies", "replies": 20_000, "amount_paise": 599_900},
]

PLANS: list[dict] = [
    {"code": "starter", "label": "Starter", "amount_paise": 49_900, "replies": 1_500,
     "social_channels": 1, "documents": 20, "popular": False},
    {"code": "pro", "label": "Pro", "amount_paise": 149_900, "replies": 6_000,
     "social_channels": 2, "documents": 100, "popular": True},
    {"code": "premium", "label": "Premium", "amount_paise": 349_900, "replies": 20_000,
     "social_channels": 3, "documents": None, "popular": False},
]

# Workspaces we run ourselves: no reply, channel or document limits.
LEGACY_PLAN = {"code": "legacy", "label": "Unlimited", "amount_paise": 0, "replies": None,
               "social_channels": None, "documents": None, "popular": False}


def get_plan(code: str) -> dict | None:
    return next((p for p in PLANS if p["code"] == code), None)


def get_pack(pack_id: str) -> dict | None:
    return next((p for p in PACKS if p["id"] == pack_id), None)
