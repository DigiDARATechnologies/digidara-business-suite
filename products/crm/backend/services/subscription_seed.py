"""Idempotently persist the approved CRM subscription catalogue."""
from __future__ import annotations

from extensions import db
from models import CrmFeature, CrmPlan, CrmPlanFeature, CrmPlanLimit
from services.subscription_catalog import CATALOGUE_VERSION, FEATURES, PLAN_DEFINITIONS


def seed_subscription_catalog() -> None:
    """Upsert catalogue metadata without touching tenant subscriptions.

    Historical Razorpay identifiers and provider records are intentionally
    retained. ``price_paise`` remains populated for the legacy model contract,
    but no new-catalogue flow uses it to initiate payment.
    """
    for key, definition in FEATURES.items():
        feature = CrmFeature.query.filter_by(key=key).first()
        if feature is None:
            feature = CrmFeature(key=key)
            db.session.add(feature)
        feature.name = definition["name"]
        feature.area = definition["area"]
        feature.is_active = True

    db.session.flush()

    approved_codes = set()
    for definition in PLAN_DEFINITIONS:
        code = definition["code"]
        approved_codes.add(code)
        plan = CrmPlan.query.filter_by(code=code).first()
        if plan is None:
            plan = CrmPlan(code=code)
            db.session.add(plan)
        plan.name = definition["name"]
        plan.price_paise = definition["monthly_price_paise"]
        plan.monthly_price_paise = definition["monthly_price_paise"]
        plan.annual_price_paise = definition["annual_price_paise"]
        plan.catalogue_version = CATALOGUE_VERSION
        plan.sort_order = definition["sort_order"]
        plan.is_active = True

    # Premium remains a valid historical code but is not an approved v2 plan.
    legacy_premium = CrmPlan.query.filter_by(code="premium").first()
    if legacy_premium is not None:
        legacy_premium.is_active = False

    db.session.flush()

    for definition in PLAN_DEFINITIONS:
        code = definition["code"]
        included = set(definition["features"])
        existing_features = {
            row.feature_key: row for row in CrmPlanFeature.query.filter_by(plan_code=code).all()
        }
        for key in FEATURES:
            row = existing_features.get(key)
            if row is None:
                row = CrmPlanFeature(plan_code=code, feature_key=key)
                db.session.add(row)
            row.included = key in included

        existing_limits = {
            row.resource_key: row for row in CrmPlanLimit.query.filter_by(plan_code=code).all()
        }
        for resource_key, value in definition["limits"].items():
            row = existing_limits.get(resource_key)
            if row is None:
                row = CrmPlanLimit(plan_code=code, resource_key=resource_key)
                db.session.add(row)
            row.limit_value = int(value)

    db.session.commit()
