-- Per-user CRM onboarding progress. Existing users remain NULL and are not
-- interrupted; newly created users receive the guide through the ORM default.
SET @has_onboarding_state = (
  SELECT COUNT(*) FROM information_schema.COLUMNS
  WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'users' AND COLUMN_NAME = 'onboarding_state_json'
);
SET @sql = IF(@has_onboarding_state = 0,
  'ALTER TABLE users ADD COLUMN onboarding_state_json TEXT NULL AFTER consent_version',
  'SELECT 1');
PREPARE stmt FROM @sql; EXECUTE stmt; DEALLOCATE PREPARE stmt;

SET @has_onboarding_completed = (
  SELECT COUNT(*) FROM information_schema.COLUMNS
  WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'users' AND COLUMN_NAME = 'onboarding_completed_at'
);
SET @sql = IF(@has_onboarding_completed = 0,
  'ALTER TABLE users ADD COLUMN onboarding_completed_at DATETIME(6) NULL AFTER onboarding_state_json',
  'SELECT 1');
PREPARE stmt FROM @sql; EXECUTE stmt; DEALLOCATE PREPARE stmt;
