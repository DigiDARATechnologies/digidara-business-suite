-- Optional campaign scope for a tenant's knowledge-base documents.
-- NULL keeps today's behavior (shared by every call of the tenant); a
-- campaign id limits the document to that campaign's calls, so a tenant can
-- give its inbound receptionist (via its linked campaign) and each outbound
-- campaign different knowledge. Applied automatically by init_db() too.
ALTER TABLE knowledge_chunks ADD COLUMN campaign_id INT NULL;
