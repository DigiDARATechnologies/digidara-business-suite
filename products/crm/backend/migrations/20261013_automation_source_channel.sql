-- Add channel provenance without guessing the channel of historical imports.
-- Run against the CRM database after backups, before copying the new backend.
SET @has_source_channel = (SELECT COUNT(*) FROM information_schema.columns
  WHERE table_schema = DATABASE() AND table_name = 'leads' AND column_name = 'source_channel');
SET @source_channel_sql = IF(@has_source_channel = 0,
  'ALTER TABLE leads ADD COLUMN source_channel VARCHAR(20) NULL', 'SELECT 1');
PREPARE source_channel_stmt FROM @source_channel_sql;
EXECUTE source_channel_stmt;
DEALLOCATE PREPARE source_channel_stmt;
-- Historical channel/source updates require an authoritative, tenant-scoped
-- Automation lead/outbox match; no replay or blanket chatbot classification.
