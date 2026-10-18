-- Track whether a login OTP was delivered through WhatsApp or email.
-- Safe to re-run on an existing CRM database.
SET NAMES utf8mb4;

SET @has_delivery_channel = (
  SELECT COUNT(*) FROM information_schema.COLUMNS
  WHERE TABLE_SCHEMA = DATABASE()
    AND TABLE_NAME = 'login_otp_challenges'
    AND COLUMN_NAME = 'delivery_channel'
);
SET @delivery_channel_sql = IF(
  @has_delivery_channel = 0,
  'ALTER TABLE login_otp_challenges ADD COLUMN delivery_channel VARCHAR(20) NOT NULL DEFAULT ''whatsapp'' AFTER delivery_status',
  'SELECT 1'
);
PREPARE delivery_channel_stmt FROM @delivery_channel_sql;
EXECUTE delivery_channel_stmt;
DEALLOCATE PREPARE delivery_channel_stmt;

SET @has_recipient_hint = (
  SELECT COUNT(*) FROM information_schema.COLUMNS
  WHERE TABLE_SCHEMA = DATABASE()
    AND TABLE_NAME = 'login_otp_challenges'
    AND COLUMN_NAME = 'recipient_hint'
);
SET @recipient_hint_sql = IF(
  @has_recipient_hint = 0,
  'ALTER TABLE login_otp_challenges ADD COLUMN recipient_hint VARCHAR(190) NULL AFTER delivery_channel',
  'SELECT 1'
);
PREPARE recipient_hint_stmt FROM @recipient_hint_sql;
EXECUTE recipient_hint_stmt;
DEALLOCATE PREPARE recipient_hint_stmt;
