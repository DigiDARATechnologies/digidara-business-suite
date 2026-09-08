-- HISTORICAL REFERENCE ONLY. Production schema authority is backend/migrations/.
-- Do not execute this standalone script for current installations.
-- ============================================================
-- DigiDARA People - Migration: Add multi-session check-in support
-- Run this once to upgrade your existing table
-- ============================================================

-- Add session_number column (1, 2, or 3)
ALTER TABLE employee_checkins 
ADD COLUMN IF NOT EXISTS session_number INT NOT NULL DEFAULT 1;

-- Add checkout_time column
ALTER TABLE employee_checkins 
ADD COLUMN IF NOT EXISTS checkout_time DATETIME DEFAULT NULL;

-- Update existing records to have session_number = 1
UPDATE employee_checkins SET session_number = 1 WHERE session_number = 0 OR session_number IS NULL;

-- Verify
DESCRIBE employee_checkins;
SELECT * FROM employee_checkins ORDER BY checkin_time DESC LIMIT 10;
