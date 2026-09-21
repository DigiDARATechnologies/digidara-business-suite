-- Per-tenant search vocabulary for the live-call knowledge lookup
-- (app/livekit_agent/memory_kb.py). A caller's word -- often a Tamil-script
-- loanword the speech-to-text produces, e.g. "ஆஃபர்" -- maps to the words the
-- tenant's own documents use. Managed by each tenant through
-- /tenant-knowledge-base/synonyms; never shared between tenants.
CREATE TABLE IF NOT EXISTS tenant_synonyms (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    tenant_id INT NOT NULL,
    lang VARCHAR(5) NOT NULL DEFAULT 'any',
    term VARCHAR(120) NOT NULL,
    expansion VARCHAR(500) NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    UNIQUE KEY uq_tenant_synonym (tenant_id, lang, term),
    INDEX idx_tenant_synonym (tenant_id)
);
