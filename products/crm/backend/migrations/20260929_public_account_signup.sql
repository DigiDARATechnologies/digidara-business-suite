-- Public email/password workspace signup fields. Safe to re-run.
SET NAMES utf8mb4;

DELIMITER $$
DROP PROCEDURE IF EXISTS add_public_signup_column_if_missing$$
CREATE PROCEDURE add_public_signup_column_if_missing(
    IN p_table VARCHAR(64),
    IN p_column VARCHAR(64),
    IN p_definition TEXT
)
BEGIN
    IF NOT EXISTS (
        SELECT 1
        FROM information_schema.COLUMNS
        WHERE TABLE_SCHEMA = DATABASE()
          AND TABLE_NAME = p_table
          AND COLUMN_NAME = p_column
    ) THEN
        SET @statement = CONCAT('ALTER TABLE `', p_table, '` ADD COLUMN `', p_column, '` ', p_definition);
        PREPARE migration_statement FROM @statement;
        EXECUTE migration_statement;
        DEALLOCATE PREPARE migration_statement;
    END IF;
END$$
DELIMITER ;

CALL add_public_signup_column_if_missing('users', 'signup_method', 'VARCHAR(30) NOT NULL DEFAULT ''admin_created''');
CALL add_public_signup_column_if_missing('users', 'terms_accepted_at', 'DATETIME(6) NULL');
CALL add_public_signup_column_if_missing('users', 'privacy_accepted_at', 'DATETIME(6) NULL');
CALL add_public_signup_column_if_missing('users', 'consent_version', 'VARCHAR(30) NULL');

CALL add_public_signup_column_if_missing('oauth_signup_transactions', 'consent_version', 'VARCHAR(30) NOT NULL DEFAULT ''2026-09-29''');
CALL add_public_signup_column_if_missing('oauth_signup_transactions', 'consent_accepted_at', 'DATETIME(6) NULL');

UPDATE oauth_signup_transactions
SET consent_accepted_at = COALESCE(consent_accepted_at, created_at)
WHERE consent_accepted_at IS NULL;

ALTER TABLE oauth_signup_transactions
    MODIFY COLUMN consent_accepted_at DATETIME(6) NOT NULL;

DROP PROCEDURE IF EXISTS add_public_signup_column_if_missing;
