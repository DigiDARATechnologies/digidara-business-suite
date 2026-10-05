"""Historical schema prerequisites, formerly owned by db.init_db. No identity writes."""

TABLES = [
    """CREATE TABLE IF NOT EXISTS employees (
    id INT AUTO_INCREMENT PRIMARY KEY,
    first_name VARCHAR(100) NOT NULL,
    last_name VARCHAR(100) NOT NULL,
    email VARCHAR(255) UNIQUE NOT NULL,
    phone VARCHAR(20),
    department VARCHAR(100),
    designation VARCHAR(100),
    basic_salary DECIMAL(10, 2) DEFAULT 0.00,
    hra DECIMAL(10, 2) DEFAULT 0.00,
    allowances DECIMAL(10, 2) DEFAULT 0.00,
    deductions DECIMAL(10, 2) DEFAULT 0.00,
    joining_date DATE,
    employment_type VARCHAR(50) DEFAULT 'Full-time',
    status VARCHAR(20) DEFAULT 'Active',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
)""",
    """CREATE TABLE IF NOT EXISTS attendance (
    id INT AUTO_INCREMENT PRIMARY KEY,
    employee_id INT NOT NULL,
    date DATE NOT NULL,
    check_in_time DATETIME,
    check_out_time DATETIME,
    total_hours DECIMAL(5, 2) DEFAULT 0.00,
    status VARCHAR(20) DEFAULT 'Absent',
    remarks VARCHAR(500),
    attendance_source VARCHAR(20) NOT NULL DEFAULT 'MANUAL',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (employee_id) REFERENCES employees(id) ON DELETE CASCADE
)""",
    """CREATE TABLE IF NOT EXISTS leave_requests (
    id INT AUTO_INCREMENT PRIMARY KEY,
    employee_id INT NOT NULL,
    leave_type VARCHAR(50),
    start_date DATE NOT NULL,
    end_date DATE NOT NULL,
    total_days INT DEFAULT 1,
    reason TEXT,
    contact_number VARCHAR(20),
    status VARCHAR(50) DEFAULT 'Pending',
    admin_remark TEXT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (employee_id) REFERENCES employees(id) ON DELETE CASCADE
)""",
    """CREATE TABLE IF NOT EXISTS users (
    id INT AUTO_INCREMENT PRIMARY KEY,
    username VARCHAR(50) UNIQUE NOT NULL,
    email VARCHAR(255) UNIQUE NOT NULL,
    password_hash VARCHAR(255) NOT NULL,
    password_set_at DATETIME NULL,
    role ENUM('Admin', 'Employee') DEFAULT 'Employee',
    account_status ENUM('Active', 'Suspended') DEFAULT 'Active',
    last_login DATETIME NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
)""",
    """CREATE TABLE IF NOT EXISTS user_settings (
    id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT UNIQUE NOT NULL,
    notify_leave_status BOOLEAN DEFAULT TRUE,
    notify_payroll BOOLEAN DEFAULT TRUE,
    notify_announcements BOOLEAN DEFAULT TRUE,
    email_notifications BOOLEAN DEFAULT TRUE,
    push_notifications BOOLEAN DEFAULT TRUE,
    theme VARCHAR(20) DEFAULT 'midnight',
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
)""",
    """CREATE TABLE IF NOT EXISTS company_profile (
    id INT AUTO_INCREMENT PRIMARY KEY,
    company_name VARCHAR(255) NOT NULL,
    address TEXT,
    contact VARCHAR(50),
    tax_id VARCHAR(100),
    support_email VARCHAR(255),
    shift_start TIME DEFAULT '09:00:00',
    shift_end TIME DEFAULT '18:00:00',
    auto_checkout BOOLEAN DEFAULT TRUE,
    gps_fence BOOLEAN DEFAULT FALSE,
    office_latitude DECIMAL(10,7) NULL,
    office_longitude DECIMAL(10,7) NULL,
    geofence_radius_meters INT NULL,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
)""",
    """CREATE TABLE IF NOT EXISTS employee_credentials (
    id INT AUTO_INCREMENT PRIMARY KEY,
    employee_id INT NOT NULL,
    username VARCHAR(100) UNIQUE NOT NULL,
    password VARCHAR(255) NOT NULL,
    role VARCHAR(50) DEFAULT 'Employee',
    account_status VARCHAR(20) DEFAULT 'Active',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (employee_id) REFERENCES employees(id) ON DELETE CASCADE
)""",
    """CREATE TABLE IF NOT EXISTS employee_checkins (
    id INT AUTO_INCREMENT PRIMARY KEY,
    employee_id INT NOT NULL,
    checkin_time DATETIME DEFAULT CURRENT_TIMESTAMP,
    checkout_time DATETIME NULL,
    session_number INT DEFAULT 1,
    latitude DECIMAL(10, 8) NULL,
    longitude DECIMAL(11, 8) NULL,
    distance FLOAT DEFAULT 0,
    work_mode VARCHAR(20) DEFAULT 'Office',
    status VARCHAR(50) DEFAULT 'Checked In',
    FOREIGN KEY (employee_id) REFERENCES employees(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci""",
    """CREATE TABLE IF NOT EXISTS payments (
    id INT AUTO_INCREMENT PRIMARY KEY,
    employee_id INT NOT NULL,
    month VARCHAR(20) NOT NULL,
    basic_salary DECIMAL(10, 2) DEFAULT 0,
    bonus DECIMAL(10, 2) DEFAULT 0,
    deductions DECIMAL(10, 2) DEFAULT 0,
    net_salary DECIMAL(10, 2) DEFAULT 0,
    status VARCHAR(20) DEFAULT 'Pending',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (employee_id) REFERENCES employees(id) ON DELETE CASCADE
)""",
    """CREATE TABLE IF NOT EXISTS payroll (
    id INT AUTO_INCREMENT PRIMARY KEY,
    employee_id INT NOT NULL,
    month VARCHAR(20) NOT NULL,
    basic_salary DECIMAL(10, 2) DEFAULT 0.00,
    hra DECIMAL(10, 2) DEFAULT 0.00,
    allowances DECIMAL(10, 2) DEFAULT 0.00,
    allowance_type VARCHAR(100) NULL,
    allowance_reason VARCHAR(500) NULL,
    allowance_manually_updated BOOLEAN DEFAULT FALSE,
    pf_deduction DECIMAL(10, 2) DEFAULT 0.00,
    tds DECIMAL(10, 2) DEFAULT 0.00,
    deductions DECIMAL(10, 2) DEFAULT 0.00,
    net_salary DECIMAL(10, 2) DEFAULT 0.00,
    status VARCHAR(20) DEFAULT 'Pending',
    payment_date DATE NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (employee_id) REFERENCES employees(id) ON DELETE CASCADE,
    UNIQUE KEY unique_employee_month (employee_id, month)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci""",
    """CREATE TABLE IF NOT EXISTS announcements (
    id INT AUTO_INCREMENT PRIMARY KEY,
    title VARCHAR(255) NOT NULL,
    message TEXT NOT NULL,
    urgency VARCHAR(50) DEFAULT 'info',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
)""",
    """CREATE TABLE IF NOT EXISTS events (
    id INT AUTO_INCREMENT PRIMARY KEY,
    title VARCHAR(255) NOT NULL,
    event_date DATE NOT NULL,
    event_type VARCHAR(100) DEFAULT 'General',
    dot_color VARCHAR(50) DEFAULT 'bg-primary'
)""",
    """CREATE TABLE IF NOT EXISTS activity (
    id INT AUTO_INCREMENT PRIMARY KEY,
    employee_id INT NOT NULL,
    task_title VARCHAR(255) NOT NULL,
    deadline DATE NOT NULL,
    status VARCHAR(50) DEFAULT 'pending',
    completion_note TEXT NULL,
    completed_at TIMESTAMP NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    FOREIGN KEY (employee_id) REFERENCES employees(id) ON DELETE CASCADE
)""",
    """CREATE TABLE IF NOT EXISTS notifications (
    id INT AUTO_INCREMENT PRIMARY KEY,
    employee_id INT NULL,
    title VARCHAR(255) NOT NULL,
    message TEXT NOT NULL,
    role VARCHAR(50) DEFAULT 'Employee',
    is_read BOOLEAN DEFAULT FALSE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (employee_id) REFERENCES employees(id) ON DELETE CASCADE
)""",
    """CREATE TABLE IF NOT EXISTS refresh_tokens (
    id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL,
    token VARCHAR(512) NOT NULL,
    expires_at DATETIME NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
    UNIQUE KEY (token)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci""",
    """CREATE TABLE IF NOT EXISTS password_resets (
    id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL,
    token VARCHAR(256) NOT NULL,
    expires_at DATETIME NOT NULL,
    used BOOLEAN DEFAULT FALSE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci""",
    """CREATE TABLE IF NOT EXISTS employee_documents (
    id INT AUTO_INCREMENT PRIMARY KEY,
    employee_id INT NOT NULL,
    document_name VARCHAR(100) NOT NULL,
    file_path VARCHAR(500) NOT NULL,
    uploaded_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (employee_id) REFERENCES employees(id) ON DELETE CASCADE,
    UNIQUE KEY unique_employee_document (employee_id, document_name)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci""",
    """CREATE TABLE IF NOT EXISTS leads (
    id INT AUTO_INCREMENT PRIMARY KEY,
    session_id VARCHAR(255) UNIQUE NOT NULL,
    name VARCHAR(255),
    email VARCHAR(255),
    phone VARCHAR(20),
    original_query TEXT,
    state VARCHAR(50) DEFAULT 'AWAITING_NAME',
    otp VARCHAR(10),
    is_verified BOOLEAN DEFAULT FALSE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci""",
    """CREATE TABLE IF NOT EXISTS resignation_requests (
    id INT AUTO_INCREMENT PRIMARY KEY,
    employee_id INT NOT NULL,
    reason TEXT NOT NULL,
    comments TEXT NULL,
    applied_date DATE NOT NULL,
    status VARCHAR(30) NOT NULL DEFAULT 'Pending',
    approved_by INT NULL,
    approved_date DATE NULL,
    notice_period_end_date DATE NULL,
    rejection_reason TEXT NULL,
    rejected_date DATE NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    FOREIGN KEY (employee_id) REFERENCES employees(id) ON DELETE CASCADE,
    FOREIGN KEY (approved_by) REFERENCES employees(id) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci""",
]

EMPLOYEE_COLUMNS = {
        'hra': "DECIMAL(10, 2) DEFAULT 0.00",
        'allowances': "DECIMAL(10, 2) DEFAULT 0.00",
        'deductions': "DECIMAL(10, 2) DEFAULT 0.00",
        'employment_type': "VARCHAR(50) DEFAULT 'Full-time'",
        'dob': "VARCHAR(50)",
        'gender': "VARCHAR(20)",
        'blood_group': "VARCHAR(10)",
        'marital_status': "VARCHAR(50)",
        'nationality': "VARCHAR(50) DEFAULT 'Indian'",
        'personal_email': "VARCHAR(255)",
        'alt_phone': "VARCHAR(20)",
        'emergency_contact': "VARCHAR(255)",
        'address_line1': "VARCHAR(255)",
        'address_line2': "VARCHAR(255)",
        'city': "VARCHAR(100)",
        'state': "VARCHAR(100)",
        'pincode': "VARCHAR(20)",
        'country': "VARCHAR(100) DEFAULT 'India'",
        'bank_holder': "VARCHAR(255)",
        'bank_name': "VARCHAR(255)",
        'bank_account': "VARCHAR(100)",
        'bank_ifsc': "VARCHAR(50)",
        'bank_branch': "VARCHAR(255)",
        'account_type': "VARCHAR(50) DEFAULT 'Savings'",
        'pf_deduction': "DECIMAL(10, 2) DEFAULT 0.00",
        'tds': "DECIMAL(10, 2) DEFAULT 0.00",
        'work_location': "VARCHAR(255)",
        'shift': "VARCHAR(100)",
        'work_days': "VARCHAR(100)",
        'weekly_off': "VARCHAR(100)",
        'upi_id': "VARCHAR(100)",
        'profile_picture': "VARCHAR(500)"
    }

PAYROLL_COLUMNS = {
        'allowance_type': "VARCHAR(100) NULL",
        'allowance_reason': "VARCHAR(500) NULL",
        'allowance_manually_updated': "BOOLEAN DEFAULT FALSE",
    }

def add_column(cursor, table, name, definition):
    cursor.execute("SELECT 1 FROM information_schema.COLUMNS WHERE TABLE_SCHEMA=DATABASE() AND TABLE_NAME=%s AND COLUMN_NAME=%s", (table, name))
    if not cursor.fetchone():
        cursor.execute(f"ALTER TABLE {table} ADD COLUMN {name} {definition}")


def upgrade(conn):
    cursor = conn.cursor()
    try:
        for statement in TABLES:
            cursor.execute(statement)
        columns = {
            'employees': EMPLOYEE_COLUMNS, 'payroll': PAYROLL_COLUMNS,
            'users': {'employee_id': 'INT NULL'},
            'leave_requests': {'contact_number': 'VARCHAR(20)', 'admin_remark': 'TEXT NULL'},
            'company_profile': {'support_email': 'VARCHAR(255)'},
            'employee_checkins': {'distance': 'FLOAT DEFAULT 0', 'checkout_time': 'DATETIME NULL', 'session_number': 'INT DEFAULT 1', 'work_mode': "VARCHAR(20) DEFAULT 'Office'"},
            'resignation_requests': {'rejection_reason': 'TEXT NULL', 'rejected_date': 'DATE NULL'},
        }
        for table, definitions in columns.items():
            for name, definition in definitions.items():
                add_column(cursor, table, name, definition)
        for name, definition in [('latitude', 'DECIMAL(10,8)'), ('longitude', 'DECIMAL(11,8)')]:
            cursor.execute(f"SHOW COLUMNS FROM employee_checkins LIKE '{name}'")
            if cursor.fetchone()[2] == 'NO':
                cursor.execute(f"ALTER TABLE employee_checkins MODIFY {name} {definition} NULL")
        conn.commit()
    finally:
        cursor.close()
