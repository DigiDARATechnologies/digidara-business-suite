-- Applied conditionally by startup migration for existing installations.
ALTER TABLE call_logs ADD COLUMN followup_time VARCHAR(5) NULL;
ALTER TABLE call_logs ADD COLUMN followup_timezone VARCHAR(64) NULL;
ALTER TABLE call_logs ADD COLUMN followup_status VARCHAR(20) NULL;
