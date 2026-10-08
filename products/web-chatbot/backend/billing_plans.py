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


def get_pack(pack_id: str) -> dict | None:
    return next((p for p in PACKS if p["id"] == pack_id), None)
