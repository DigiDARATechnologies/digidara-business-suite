"""Manage paid dedicated-number slots by hand (payments made to DigiDARA directly).

Run inside the backend container, from /srv/app:
  python scripts/number_slots.py list   --tenant 12
  python scripts/number_slots.py grant  --tenant 12 --months 1          # new slot
  python scripts/number_slots.py grant  --tenant 12 --months 1 --slot 5 # renew slot 5
  python scripts/number_slots.py end    --slot 5                        # stop now (releases the extra number)
  python scripts/number_slots.py create-razorpay-plan                   # once, for online checkout
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.database.db import get_db_connection  # noqa: E402
from app.services import number_slot_service as slots  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["list", "grant", "end", "create-razorpay-plan"])
    parser.add_argument("--tenant", type=int)
    parser.add_argument("--months", type=int, default=1)
    parser.add_argument("--slot", type=int)
    args = parser.parse_args()
    db = get_db_connection()
    try:
        if args.action == "list":
            for row in slots.list_slots(db, args.tenant):
                print(row)
            print("live slots:", slots.live_slot_count(db, args.tenant), "| numbers held:", len(slots.numbers_held(db, args.tenant)))
        elif args.action == "grant":
            print(slots.grant_manual(db, args.tenant, months=args.months, slot_id=args.slot))
        elif args.action == "end":
            print("released:", slots.end_slot(db, args.slot))
        elif args.action == "create-razorpay-plan":
            from app.services import razorpay_service
            cur = db.cursor()
            cur.execute("SELECT price_inr_paise, razorpay_plan_id FROM addon_plans WHERE code='phone_number'")
            row = cur.fetchone()
            if row and row.get("razorpay_plan_id"):
                print("already exists:", row["razorpay_plan_id"])
                return
            plan = razorpay_service.create_plan("phone_number", "Dedicated phone number", int(row["price_inr_paise"]))
            cur.execute("UPDATE addon_plans SET razorpay_plan_id=%s WHERE code='phone_number'", (plan["id"],))
            db.commit()
            print("created:", plan["id"])
    finally:
        db.close()


if __name__ == "__main__":
    main()
