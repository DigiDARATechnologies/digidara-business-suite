ALTER TABLE app_users DROP COLUMN password_changed_at;
DROP TABLE IF EXISTS password_reset_tokens;
