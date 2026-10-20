-- Reversible tenant deletion metadata. The application also applies this
-- additive column during rolling deployment for zero-downtime compatibility.
ALTER TABLE tenants
    ADD COLUMN deleted_at DATETIME NULL AFTER extra_user_count;
