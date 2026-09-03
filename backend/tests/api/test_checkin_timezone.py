import datetime
from pathlib import Path

from routes.checkin import application_now


def test_application_now_uses_india_business_time():
    expected = datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None) + datetime.timedelta(hours=5, minutes=30)
    assert abs((application_now() - expected).total_seconds()) < 2


def test_checkin_writes_do_not_depend_on_database_server_timezone():
    source = (Path(__file__).resolve().parents[2] / "routes" / "checkin.py").read_text(encoding="utf-8")
    assert "NOW()" not in source
    assert "CURDATE()" not in source
    assert "event_time = application_now()" in source
