from config import Config


def test_ai_sql_is_disabled_by_default():
    assert Config.AI_SQL_ENABLED is False
