-- One person may hold exactly one CRM account, regardless of tenant or role.
-- Resolve any duplicate emails/provider identities reported below before
-- applying this migration. Safe to re-run.

DELIMITER $$

DROP PROCEDURE IF EXISTS enforce_global_user_identity$$
CREATE PROCEDURE enforce_global_user_identity()
BEGIN
    IF EXISTS (
        SELECT 1
        FROM users
        GROUP BY email
        HAVING COUNT(*) > 1
        LIMIT 1
    ) THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'Duplicate user emails must be merged before enforcing one CRM account per person';
    END IF;

    IF EXISTS (
        SELECT 1
        FROM user_identities
        GROUP BY provider, issuer, provider_subject
        HAVING COUNT(*) > 1
        LIMIT 1
    ) THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'Duplicate external identities must be merged before enforcing one CRM account per person';
    END IF;

    IF EXISTS (
        SELECT 1 FROM information_schema.STATISTICS
        WHERE TABLE_SCHEMA = DATABASE()
          AND TABLE_NAME = 'users'
          AND INDEX_NAME = 'uq_users_tenant_email'
    ) THEN
        ALTER TABLE users DROP INDEX uq_users_tenant_email;
    END IF;

    IF NOT EXISTS (
        SELECT 1 FROM information_schema.STATISTICS
        WHERE TABLE_SCHEMA = DATABASE()
          AND TABLE_NAME = 'users'
          AND INDEX_NAME = 'uq_users_email'
    ) THEN
        ALTER TABLE users ADD UNIQUE KEY uq_users_email (email);
    END IF;

    IF EXISTS (
        SELECT 1 FROM information_schema.STATISTICS
        WHERE TABLE_SCHEMA = DATABASE()
          AND TABLE_NAME = 'user_identities'
          AND INDEX_NAME = 'uq_user_identities_provider_subject_tenant'
    ) THEN
        ALTER TABLE user_identities DROP INDEX uq_user_identities_provider_subject_tenant;
    END IF;

    IF NOT EXISTS (
        SELECT 1 FROM information_schema.STATISTICS
        WHERE TABLE_SCHEMA = DATABASE()
          AND TABLE_NAME = 'user_identities'
          AND INDEX_NAME = 'uq_user_identities_provider_subject'
    ) THEN
        ALTER TABLE user_identities
            ADD UNIQUE KEY uq_user_identities_provider_subject (provider, issuer, provider_subject);
    END IF;
END$$

CALL enforce_global_user_identity()$$
DROP PROCEDURE IF EXISTS enforce_global_user_identity$$

DELIMITER ;
