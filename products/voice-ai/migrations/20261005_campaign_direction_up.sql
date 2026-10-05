-- Which calls a campaign is for and which of the tenant's numbers it uses.
-- 'inbound' answers calls to phone_number (via its receptionist), 'outbound'
-- dials from it, 'both' does both. Existing campaigns stay 'outbound'.
-- Applied automatically by init_db() too.
ALTER TABLE campaigns ADD COLUMN call_direction VARCHAR(10) NOT NULL DEFAULT 'outbound';
ALTER TABLE campaigns ADD COLUMN phone_number VARCHAR(30) NULL;
