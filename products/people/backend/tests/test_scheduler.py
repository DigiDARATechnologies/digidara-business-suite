from pathlib import Path


def test_scheduler_is_dedicated_single_instance_and_runs_immediately():
    source = (Path(__file__).resolve().parents[1] / "scheduler.py").read_text(encoding="utf-8")
    assert "BlockingScheduler" in source
    assert "max_instances=1" in source
    assert "coalesce=True" in source
    assert "next_run_time=" in source
    assert "HIKCENTRAL_SYNC_INTERVAL_MINUTES" in source
    assert "execute_integration(conn, tenant_id, integration_id," in source
