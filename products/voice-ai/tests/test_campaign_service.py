"""Tests for campaign_service's Q&A-bank wiring (app/services/
campaign_qa_service.py's own generation/matching logic is covered in
tests/test_campaign_qa_service.py). generate_qa_bank/invalidate_qa_index
are mocked throughout -- these tests are about *when* they're called, not
what they do.
"""

import unittest
from unittest.mock import MagicMock, patch

from app.schemas.campaign import CampaignCreate, CampaignUpdate
from app.services import campaign_service


def _mock_db(fetchone_returns):
    """fetchone_returns: values returned by successive cursor.fetchone()
    calls, in order (get_campaign_by_id is called once per create/update)."""
    db = MagicMock()
    cursor = MagicMock()
    db.cursor.return_value = cursor
    cursor.fetchone.side_effect = fetchone_returns
    cursor.lastrowid = 5
    return db, cursor


class CreateCampaignTests(unittest.TestCase):
    @patch("app.services.campaign_service.campaign_qa_service.schedule_qa_bank")
    def test_generates_the_qa_bank_for_the_new_campaign(self, generate_mock):
        created_row = {"id": 5, "tenant_id": 1, "campaign_name": "A", "objective": "obj", "ai_prompt": "prompt"}
        db, _cursor = _mock_db([created_row])
        result = campaign_service.create_campaign(
            db, 1, CampaignCreate(campaign_name="A", objective="obj", ai_prompt="prompt"),
        )
        self.assertEqual(created_row, result)
        generate_mock.assert_called_once_with(1, 5, created_row)


class UpdateCampaignTests(unittest.TestCase):
    @patch("app.services.campaign_service.campaign_qa_service.schedule_qa_bank")
    def test_regenerates_when_the_objective_changes(self, generate_mock):
        """Cache invalidation on a successful regeneration is
        generate_qa_bank's own responsibility now (tested in
        test_campaign_qa_service.py) -- a real call caught a bug where a
        direct generate_qa_bank() call bypassing this update path left a
        long-running server's cache stale, so it must not depend on this
        caller remembering to invalidate separately."""
        existing = {"id": 5, "tenant_id": 1, "campaign_name": "A", "objective": "old", "ai_prompt": "prompt"}
        updated = {"id": 5, "tenant_id": 1, "campaign_name": "A", "objective": "new", "ai_prompt": "prompt"}
        db, _cursor = _mock_db([existing, updated])
        result = campaign_service.update_campaign(
            db, 5, 1, CampaignUpdate(objective="new"),
        )
        self.assertEqual(updated, result)
        generate_mock.assert_called_once_with(1, 5, updated)

    @patch("app.services.campaign_service.campaign_qa_service.schedule_qa_bank")
    def test_regenerates_when_the_ai_prompt_changes(self, generate_mock):
        existing = {"id": 5, "tenant_id": 1, "campaign_name": "A", "objective": "obj", "ai_prompt": "old"}
        updated = {"id": 5, "tenant_id": 1, "campaign_name": "A", "objective": "obj", "ai_prompt": "new"}
        db, _cursor = _mock_db([existing, updated])
        campaign_service.update_campaign(db, 5, 1, CampaignUpdate(ai_prompt="new"))
        generate_mock.assert_called_once()

    @patch("app.services.campaign_service.campaign_qa_service.schedule_qa_bank")
    def test_name_only_change_does_not_regenerate(self, generate_mock):
        """The Q&A bank only depends on objective/ai_prompt -- renaming a
        campaign shouldn't cost an LLM call for no reason."""
        existing = {"id": 5, "tenant_id": 1, "campaign_name": "old name", "objective": "obj", "ai_prompt": "prompt"}
        updated = {"id": 5, "tenant_id": 1, "campaign_name": "new name", "objective": "obj", "ai_prompt": "prompt"}
        db, _cursor = _mock_db([existing, updated])
        result = campaign_service.update_campaign(
            db, 5, 1, CampaignUpdate(campaign_name="new name"),
        )
        self.assertEqual(updated, result)
        generate_mock.assert_not_called()

    @patch("app.services.campaign_service.campaign_qa_service.schedule_qa_bank")
    def test_missing_campaign_returns_none_without_generating(self, generate_mock):
        db, _cursor = _mock_db([None])
        result = campaign_service.update_campaign(db, 999, 1, CampaignUpdate(objective="new"))
        self.assertIsNone(result)
        generate_mock.assert_not_called()


class DeleteCampaignTests(unittest.TestCase):
    @patch("app.services.campaign_service.campaign_qa_service.invalidate_qa_index")
    def test_deletes_qa_pairs_before_the_campaign_and_invalidates_the_cache(self, invalidate_mock):
        existing = {"id": 5, "tenant_id": 1, "campaign_name": "A", "objective": "obj", "ai_prompt": "prompt"}
        db, cursor = _mock_db([existing])
        # No receptionist answers with this campaign, so deleting it is allowed.
        with patch.object(campaign_service.campaign_number_service, "receptionists_using_campaign", return_value=[]):
            result = campaign_service.delete_campaign(db, 5, 1)
        self.assertTrue(result)

        # call_args_list[0] is get_campaign_by_id's own existence-check SELECT.
        qa_delete_sql, qa_delete_params = cursor.execute.call_args_list[1].args
        self.assertIn("DELETE FROM campaign_qa_pairs", qa_delete_sql)
        self.assertEqual((5, 1), qa_delete_params)

        campaign_delete_sql, _ = cursor.execute.call_args_list[2].args
        self.assertIn("DELETE FROM campaigns", campaign_delete_sql)
        invalidate_mock.assert_called_once_with(1, 5)


if __name__ == "__main__":
    unittest.main()
