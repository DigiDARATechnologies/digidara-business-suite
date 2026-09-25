"""BUG-020 (Voice AI Bugs, Low): campaign save blocked on a synchronous 60 s LLM call.

create/update ran generate_qa_bank() inline, so saving a campaign waited on an
OpenAI request. The bank is now generated in a background thread with its own DB
connection; only the newest save's result is stored and a delete cancels it.
"""

import threading
import time
import unittest
from unittest.mock import MagicMock, patch

from app.schemas.campaign import CampaignCreate, CampaignUpdate
from app.services import campaign_qa_service as qa
from app.services import campaign_service

PAIRS = {"pairs": [{"question_ta": "q", "question_en": "q", "answer_ta": "a", "answer_en": "a"}]}


def _db(rows):
    db = MagicMock()
    cursor = db.cursor.return_value
    cursor.fetchone.side_effect = rows
    cursor.lastrowid = 5
    return db, cursor


def _writes(db):
    return [c.args[0] for c in db.cursor.return_value.execute.call_args_list + db.cursor.return_value.executemany.call_args_list
            if "campaign_qa_pairs" in c.args[0] and not c.args[0].lstrip().startswith("SELECT")]


class SaveDoesNotWaitTests(unittest.TestCase):
    def test_create_returns_before_a_slow_llm_call_finishes(self):
        release = threading.Event()

        def slow(*_a, **_k):
            release.wait(5)
            return PAIRS

        row = {"id": 5, "tenant_id": 1, "campaign_name": "A", "objective": "o", "ai_prompt": "p"}
        db, _ = _db([row])
        worker_db = MagicMock()
        with patch.object(qa, "resolve_openai_api_key", return_value="k"), \
             patch.object(qa, "get_fast_context", return_value="facts"), \
             patch.object(qa, "_openai_chat_json", side_effect=slow), \
             patch("app.database.db.get_db_connection", return_value=worker_db):
            started = time.monotonic()
            result = campaign_service.create_campaign(db, 1, CampaignCreate(campaign_name="A", objective="o", ai_prompt="p"))
            elapsed = time.monotonic() - started
            self.assertEqual(row, result)
            self.assertLess(elapsed, 1.0, "the save must not wait on the LLM")
            self.assertEqual([], _writes(db), "the request's own connection is never used for the bank")
            release.set()
            for t in threading.enumerate():
                if t.name == "campaign-qa-1-5":
                    t.join(5)
        self.assertTrue(_writes(worker_db), "the bank is stored on the worker's own connection")
        worker_db.close.assert_called_once()


class OnlyTheNewestSaveWinsTests(unittest.TestCase):
    def setUp(self):
        qa._GEN_VERSION.clear()

    def test_a_superseded_run_discards_its_result(self):
        v1 = qa._bump_version(1, 7)
        qa._bump_version(1, 7)                       # a newer save
        db = MagicMock()
        with patch.object(qa, "resolve_openai_api_key", return_value="k"), \
             patch.object(qa, "get_fast_context", return_value=""), \
             patch.object(qa, "_openai_chat_json", return_value=PAIRS):
            ok = qa.generate_qa_bank(db, 1, 7, {}, is_current=lambda: qa._version_is_current(1, 7, v1))
        self.assertFalse(ok)
        self.assertEqual([], _writes(db))

    def test_the_current_run_is_stored(self):
        v = qa._bump_version(1, 7)
        db = MagicMock()
        with patch.object(qa, "resolve_openai_api_key", return_value="k"), \
             patch.object(qa, "get_fast_context", return_value=""), \
             patch.object(qa, "_openai_chat_json", return_value=PAIRS):
            ok = qa.generate_qa_bank(db, 1, 7, {}, is_current=lambda: qa._version_is_current(1, 7, v))
        self.assertTrue(ok)
        self.assertTrue(_writes(db))

    def test_delete_cancels_an_in_flight_run(self):
        v = qa._bump_version(1, 7)
        qa.cancel_qa_generation(1, 7)
        self.assertFalse(qa._version_is_current(1, 7, v))

    def test_versions_are_per_tenant_and_campaign(self):
        a = qa._bump_version(1, 7)
        qa._bump_version(2, 7)
        qa._bump_version(1, 8)
        self.assertTrue(qa._version_is_current(1, 7, a))

    def test_delete_campaign_calls_cancel(self):
        db, _ = _db([{"id": 5}])
        with patch.object(campaign_service.campaign_qa_service, "cancel_qa_generation") as cancel, \
             patch.object(campaign_service.campaign_qa_service, "invalidate_qa_index"):
            campaign_service.delete_campaign(db, 5, 1)
        cancel.assert_called_once_with(1, 5)


class NeverRaisesTests(unittest.TestCase):
    def test_a_failed_store_is_swallowed_and_rolled_back(self):
        db = MagicMock()
        db.cursor.return_value.executemany.side_effect = RuntimeError("FK: campaign deleted")
        with patch.object(qa, "resolve_openai_api_key", return_value="k"), \
             patch.object(qa, "get_fast_context", return_value=""), \
             patch.object(qa, "_openai_chat_json", return_value=PAIRS):
            self.assertFalse(qa.generate_qa_bank(db, 1, 7, {}))
        db.rollback.assert_called_once()

    def test_no_db_connection_in_the_worker_is_harmless(self):
        with patch("app.database.db.get_db_connection", side_effect=RuntimeError("db down")):
            qa._run_scheduled(1, 7, {}, qa._bump_version(1, 7))   # must not raise

    def test_update_that_only_renames_schedules_nothing(self):
        existing = {"id": 5, "tenant_id": 1, "campaign_name": "a", "objective": "o", "ai_prompt": "p"}
        db, _ = _db([existing, {**existing, "campaign_name": "b"}])
        with patch.object(campaign_service.campaign_qa_service, "schedule_qa_bank") as schedule:
            campaign_service.update_campaign(db, 5, 1, CampaignUpdate(campaign_name="b"))
        schedule.assert_not_called()


if __name__ == "__main__":
    unittest.main()
