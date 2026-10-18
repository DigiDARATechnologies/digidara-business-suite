-- Record one-time tenant-owner welcome email delivery.
-- Safe to re-run on an existing CRM database.
SET NAMES utf8mb4;

SET @has_welcome_email_sent_at = (
  SELECT COUNT(*) FROM information_schema.COLUMNS
  WHERE TABLE_SCHEMA = DATABASE()
    AND TABLE_NAME = 'users'
    AND COLUMN_NAME = 'welcome_email_sent_at'
);
SET @welcome_email_sql = IF(
  @has_welcome_email_sent_at = 0,
  'ALTER TABLE users ADD COLUMN welcome_email_sent_at DATETIME NULL AFTER last_login',
  'SELECT 1'
);
PREPARE welcome_email_stmt FROM @welcome_email_sql;
EXECUTE welcome_email_stmt;
DEALLOCATE PREPARE welcome_email_stmt;
