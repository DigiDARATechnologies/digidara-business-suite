"""Preview tenant-7 historical form; --apply is an explicit deployment action.

Run after database backup and code deployment. Never changes other tenants.
"""
import argparse
import json
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app import create_app
from extensions import db
from models import CompanySettings, User
from services.lead_customization_service import config_for_tenant
from services.historical_import_form import with_historical_import_form


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply",action="store_true")
    args=parser.parse_args()
    with create_app().app_context():
        owner=User.query.filter_by(tenant_id=7,email="digidaratechnologies@gmail.com").first()
        if not owner:
            raise SystemExit("Destination account mismatch")
        settings=CompanySettings.query.filter_by(tenant_id=7).with_for_update().one()
        configuration=config_for_tenant(7)
        updated=with_historical_import_form(configuration)
        if args.apply:
            settings.lead_customization_json=json.dumps(updated,ensure_ascii=False)
            db.session.commit()
        else:
            db.session.rollback()
        print(json.dumps({"tenant_id":7,"mode":"applied" if args.apply else "preview",
                          "form":"historical_import","already_present":updated==configuration}))


if __name__=="__main__":main()
