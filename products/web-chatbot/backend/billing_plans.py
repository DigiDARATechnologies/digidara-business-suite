"""Pricing constants -- kept import-free so models.py can use them.

PLACEHOLDER PRICES: adjust PACKS / TRIAL_TOKENS to your own margins. As a
reference point, gpt-4o-mini costs roughly Rs 20-25 per 1M blended tokens, so
these packs sell at about 10x cost. Prices are in paise (1 INR = 100 paise),
which is what Razorpay expects.
"""

# Granted once to every new tenant (and backfilled to existing ones).
TRIAL_TOKENS = 100_000

PACKS: list[dict] = [
    {"id": "starter", "label": "Starter", "tokens": 500_000, "amount_paise": 14_900},
    {"id": "growth", "label": "Growth", "tokens": 2_000_000, "amount_paise": 49_900, "popular": True},
    {"id": "scale", "label": "Scale", "tokens": 10_000_000, "amount_paise": 199_900},
]


# Monthly plans (approved launch pricing, Oct 2026). Prices exclude GST.
# Tokens are credited once per paid month; packs above remain top-ups.
PLANS: list[dict] = [
    {"code": "starter", "label": "Starter", "amount_paise": 99_900, "tokens": 1_000_000,
     "channels": ["website", "whatsapp"], "documents": 20, "popular": False},
    {"code": "pro", "label": "Pro", "amount_paise": 249_900, "tokens": 4_000_000,
     "channels": ["website", "whatsapp", "instagram", "messenger"], "documents": 100, "popular": True},
    {"code": "premium", "label": "Premium", "amount_paise": 599_900, "tokens": 12_000_000,
     "channels": ["website", "whatsapp", "instagram", "messenger"], "documents": None, "popular": False},
]


def get_plan(code: str) -> dict | None:
    return next((p for p in PLANS if p["code"] == code), None)


def get_pack(pack_id: str) -> dict | None:
    return next((p for p in PACKS if p["id"] == pack_id), None)
