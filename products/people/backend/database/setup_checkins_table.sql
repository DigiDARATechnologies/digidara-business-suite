-- HISTORICAL REFERENCE ONLY. Production schema authority is backend/migrations/.
-- Do not execute this standalone script for current installations.
-- ============================================================
-- DigiDARA People - Employee Check-In System Database Setup
-- ============================================================

-- Create employee_checkins table if it doesn't exist
CREATE TABLE IF NOT EXISTS employee_checkins (
    id INT AUTO_INCREMENT PRIMARY KEY,
    employee_id INT NOT NULL,
    checkin_time DATETIME DEFAULT CURRENT_TIMESTAMP,
    latitude DECIMAL(10, 8) NOT NULL,
    longitude DECIMAL(11, 8) NOT NULL,
    status VARCHAR(50) DEFAULT 'Checked In',
    FOREIGN KEY (employee_id) REFERENCES employees(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Create indexes for better query performance
CREATE INDEX IF NOT EXISTS idx_employee_checkins_employee_id 
ON employee_checkins(employee_id);

CREATE INDEX IF NOT EXISTS idx_employee_checkins_checkin_time 
ON employee_checkins(checkin_time);

CREATE INDEX IF NOT EXISTS idx_employee_checkins_employee_date 
ON employee_checkins(employee_id, checkin_time);

-- Verify table creation
DESCRIBE employee_checkins;

-- Show current check-in records (if any)
SELECT * FROM employee_checkins ORDER BY checkin_time DESC LIMIT 10;

-- ============================================================
-- END OF SETUP
-- ============================================================
