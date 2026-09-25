"""BUG-016 (Voice AI Bugs, Medium): /calls/logs made up to 10 provider CDR calls on every poll.

The Live Calls screen polls GET /calls/logs every few seconds and each poll ran
reconcile_unstarted_provider_calls, which asked the telephony provider about the
same (up to 10) still-open calls again every time -- provider API load and rate
limits proportional to polling frequency. A call is now looked up at most once
per cooldown, without starving calls that come later in the queue.
"""

import unittest
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from app.services import call_reconciliation_service as service


def _connection(call_ids):
    connection = MagicMock()
    connection.cursor.return_value.fetchall.return_value = [
        {"id": index, "call_sid": call_id, "provider_call_id": call_id} for index, call_id in enumerate(call_ids, start=1)
    ]
    return connection


def _active_provider():
    provider = MagicMock()
    provider.get_call.return_value = SimpleNamespace(
        status="ANSWER", duration_seconds=0, billed_duration_seconds=0, cost_usd=0, metadata={},
    )
    return provider


class CooldownTests(unittest.TestCase):
    def setUp(self):
        service.reset_lookup_cooldown()
        self.addCleanup(service.reset_lookup_cooldown)

    def _poll(self, connection, provider, now, tenant_id=7):
        with patch.object(service.time, "monotonic", return_value=now):
            return service.reconcile_unstarted_provider_calls(connection, tenant_id, provider=provider)

    def test_repeated_polls_ask_the_provider_once_per_call_per_cooldown(self):
        connection, provider = _connection(["c1", "c2", "c3"]), _active_provider()
        for poll in range(12):  # 12 polls, 5 seconds apart = one minute of a Live Calls screen
            self._poll(connection, provider, now=1000.0 + poll * 5)
        self.assertEqual(3, provider.get_call.call_count, "one lookup per call, not one per poll")

    def test_a_call_is_looked_up_again_after_the_cooldown(self):
        connection, provider = _connection(["c1"]), _active_provider()
        self._poll(connection, provider, now=1000.0)
        self._poll(connection, provider, now=1000.0 + service._LOOKUP_COOLDOWN_SECONDS - 1)
        self.assertEqual(1, provider.get_call.call_count)
        self._poll(connection, provider, now=1000.0 + service._LOOKUP_COOLDOWN_SECONDS + 1)
        self.assertEqual(2, provider.get_call.call_count)

    def test_calls_beyond_the_per_poll_limit_are_not_starved(self):
        ids = [f"call-{n}" for n in range(15)]  # the SELECT always returns these oldest-first
        connection, provider = _connection(ids), _active_provider()
        self._poll(connection, provider, now=1000.0)
        self.assertEqual(10, provider.get_call.call_count, "at most 10 provider lookups per poll")
        self._poll(connection, provider, now=1005.0)
        looked_up = [call.args[0] for call in provider.get_call.call_args_list]
        self.assertEqual(sorted(ids), sorted(looked_up), "the next poll reaches the remaining 5, never repeats the first 10")
        self.assertEqual(15, provider.get_call.call_count)

    def test_a_failed_lookup_also_waits_out_the_cooldown(self):
        connection, provider = _connection(["c1"]), MagicMock()
        provider.get_call.side_effect = RuntimeError("provider 429")
        self._poll(connection, provider, now=1000.0)
        self._poll(connection, provider, now=1005.0)
        self.assertEqual(1, provider.get_call.call_count, "an erroring provider must not be hammered on every poll")

    def test_the_cooldown_is_per_tenant(self):
        provider = _active_provider()
        self._poll(_connection(["shared-id"]), provider, now=1000.0, tenant_id=1)
        self._poll(_connection(["shared-id"]), provider, now=1001.0, tenant_id=2)
        self.assertEqual(2, provider.get_call.call_count)

    def test_a_terminal_call_is_still_recovered_on_its_first_lookup(self):
        connection = _connection(["c1"])
        provider = MagicMock()
        provider.get_call.return_value = SimpleNamespace(
            status="ANSWER", duration_seconds=6, billed_duration_seconds=60, cost_usd=0.01,
            metadata={"hangup_cause": "Error Reaching Answer URL"},
        )
        with patch.object(service.call_log_service, "finalize_call_log") as finalize:
            self.assertEqual(1, self._poll(connection, provider, now=1000.0))
        finalize.assert_called_once()

    def test_the_cache_stays_bounded(self):
        for index in range(2500):
            service._remember_lookup((1, f"old-{index}"), now=1.0)
        service._remember_lookup((1, "fresh"), now=100000.0)
        self.assertLess(len(service._last_lookup), 2000)


if __name__ == "__main__":
    unittest.main()
