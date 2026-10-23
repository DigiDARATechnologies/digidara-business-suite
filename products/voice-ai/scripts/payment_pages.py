"""Review and apply Razorpay Payment Page payments.

A payment whose email matches no single workspace is stored as 'unmatched'
and grants nothing. Run inside the backend container, from /srv/app:
  python scripts/payment_pages.py list                         # unmatched payments
  python scripts/payment_pages.py list --all                   # every payment
  python scripts/payment_pages.py apply --payment 7 --tenant 12
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.database.db import get_db_connection  # noqa: E402
from app.services import payment_page_service  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["list", "apply"])
    parser.add_argument("--all", action="store_true")
    parser.add_argument("--payment", type=int)
    parser.add_argument("--tenant", type=int)
    args = parser.parse_args()
    db = get_db_connection()
    try:
        if args.action == "list":
            cur = db.cursor()
            where = "" if args.all else " WHERE status='unmatched'"
            cur.execute("SELECT * FROM payment_page_payments" + where + " ORDER BY id DESC LIMIT 100")
            for row in cur.fetchall() or []:
                print(row)
        else:
            if not args.payment or not args.tenant:
                parser.error("apply needs --payment and --tenant")
            print("paid until:", payment_page_service.apply_payment(db, args.payment, args.tenant))
    finally:
        db.close()


if __name__ == "__main__":
    main()
