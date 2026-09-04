import mysql.connector
import sys
from config import Config

def get_db_connection():
    try:
        # Create a new connection each time this is called
        return mysql.connector.connect(
            host=Config.DB_HOST,
            user=Config.DB_USER,
            password=Config.DB_PASSWORD,
            database=Config.DB_NAME,
            port=Config.DB_PORT
        )
    except mysql.connector.Error as err:
        print(f"Error connecting to MySQL: {err}")
        raise

def init_db():
    # Helper to create tables if they don't exist
    conn = get_db_connection()
    if not conn:
        raise ConnectionError("Unable to connect to MySQL database.")
        
    cursor = conn.cursor()
    # Create Employees table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS employees (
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
        )
    """)

    # Migration: Add missing columns if table already existed
    columns_to_add = {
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
    
    for col_name, col_def in columns_to_add.items():
        try:
            cursor.execute(f"SHOW COLUMNS FROM employees LIKE '{col_name}'")
            if not cursor.fetchone():
                print(f"Migrating: Adding {col_name} to employees table...")
                cursor.execute(f"ALTER TABLE employees ADD COLUMN {col_name} {col_def}")
                conn.commit()
        except mysql.connector.Error as e:
            print(f"Error migrating column {col_name}: {e}")
    
    # Create Attendance table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS attendance (
            id INT AUTO_INCREMENT PRIMARY KEY,
            employee_id INT NOT NULL,
            date DATE NOT NULL,
            check_in_time DATETIME,
            check_out_time DATETIME,
            total_hours DECIMAL(5, 2) DEFAULT 0.00,
            status VARCHAR(20) DEFAULT 'Absent',
            remarks VARCHAR(500),
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (employee_id) REFERENCES employees(id) ON DELETE CASCADE
        )
    """)

    # Create Leave Requests table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS leave_requests (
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
        )
    """)
    
    # Create Users table for authentication
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INT AUTO_INCREMENT PRIMARY KEY,
            username VARCHAR(50) UNIQUE NOT NULL,
            email VARCHAR(255) UNIQUE NOT NULL,
            password_hash VARCHAR(255) NOT NULL,
            role ENUM('Admin', 'Employee') DEFAULT 'Employee',
            account_status ENUM('Active', 'Suspended') DEFAULT 'Active',
            last_login DATETIME NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)
    
    # Ensure employee_id column exists (Migration for existing tables)
    cursor.execute("SHOW COLUMNS FROM users LIKE 'employee_id'")
    if not cursor.fetchone():
        print("Migrating: Adding employee_id to users table...")
        cursor.execute("ALTER TABLE users ADD COLUMN employee_id INT NULL")
        cursor.execute("ALTER TABLE users ADD FOREIGN KEY (employee_id) REFERENCES employees(id) ON DELETE SET NULL")

    # Add contact_number to leave_requests if missing
    cursor.execute("SHOW COLUMNS FROM leave_requests LIKE 'contact_number'")
    if not cursor.fetchone():
        print("Migrating: Adding contact_number to leave_requests...")
        cursor.execute("ALTER TABLE leave_requests ADD COLUMN contact_number VARCHAR(20)")
        conn.commit()

    # Add admin_remark to leave_requests if missing
    cursor.execute("SHOW COLUMNS FROM leave_requests LIKE 'admin_remark'")
    if not cursor.fetchone():
        print("Migrating: Adding admin_remark to leave_requests...")
        cursor.execute("ALTER TABLE leave_requests ADD COLUMN admin_remark TEXT NULL")
        conn.commit()

    # Create User Settings table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS user_settings (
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
        )
    """)

    # Create Company Profile table used by the Settings page.
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS company_profile (
            id INT AUTO_INCREMENT PRIMARY KEY,
            company_name VARCHAR(255) NOT NULL,
            address TEXT,
            contact VARCHAR(50),
            tax_id VARCHAR(100),
            support_email VARCHAR(255),
            shift_start TIME DEFAULT '09:00:00',
            shift_end TIME DEFAULT '18:00:00',
            auto_checkout BOOLEAN DEFAULT TRUE,
            gps_fence BOOLEAN DEFAULT TRUE,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
        )
    """)

    # Older deployments may already have company_profile without this field.
    cursor.execute("SHOW COLUMNS FROM company_profile LIKE 'support_email'")
    if not cursor.fetchone():
        try:
            print("Migrating: Adding support_email to company_profile...")
            cursor.execute("ALTER TABLE company_profile ADD COLUMN support_email VARCHAR(255)")
        except mysql.connector.Error as e:
            # Hosted databases may allow data writes but deny schema changes.
            # Settings saving remains compatible with the older schema.
            print(f"Warning: Could not add company_profile.support_email: {e}")
            conn.rollback()
    
    # Create Employee Credentials table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS employee_credentials (
            id INT AUTO_INCREMENT PRIMARY KEY,
            employee_id INT NOT NULL,
            username VARCHAR(100) UNIQUE NOT NULL,
            password VARCHAR(255) NOT NULL,
            role VARCHAR(50) DEFAULT 'Employee',
            account_status VARCHAR(20) DEFAULT 'Active',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (employee_id) REFERENCES employees(id) ON DELETE CASCADE
        )
    """)



    # Create Employee Check-ins table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS employee_checkins (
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
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
    """)

    # Migration: Add checkout_time and session_number to employee_checkins
    cursor.execute("SHOW COLUMNS FROM employee_checkins LIKE 'distance'")
    if not cursor.fetchone():
        print("Migrating: Adding distance to employee_checkins table...")
        cursor.execute("ALTER TABLE employee_checkins ADD COLUMN distance FLOAT DEFAULT 0")
        conn.commit()
    cursor.execute("SHOW COLUMNS FROM employee_checkins LIKE 'checkout_time'")
    if not cursor.fetchone():
        print("Migrating: Adding checkout_time to employee_checkins table...")
        cursor.execute("ALTER TABLE employee_checkins ADD COLUMN checkout_time DATETIME NULL")
    
    cursor.execute("SHOW COLUMNS FROM employee_checkins LIKE 'session_number'")
    if not cursor.fetchone():
        print("Migrating: Adding session_number to employee_checkins table...")
        cursor.execute("ALTER TABLE employee_checkins ADD COLUMN session_number INT DEFAULT 1")

    cursor.execute("SHOW COLUMNS FROM employee_checkins LIKE 'work_mode'")
    if not cursor.fetchone():
        print("Migrating: Adding work_mode to employee_checkins table...")
        cursor.execute("ALTER TABLE employee_checkins ADD COLUMN work_mode VARCHAR(20) DEFAULT 'Office'")

    # Remote work sessions intentionally do not use office GPS coordinates.
    cursor.execute("SHOW COLUMNS FROM employee_checkins LIKE 'latitude'")
    latitude_column = cursor.fetchone()
    if latitude_column and latitude_column[2] == 'NO':
        cursor.execute("ALTER TABLE employee_checkins MODIFY latitude DECIMAL(10, 8) NULL")

    cursor.execute("SHOW COLUMNS FROM employee_checkins LIKE 'longitude'")
    longitude_column = cursor.fetchone()
    if longitude_column and longitude_column[2] == 'NO':
        cursor.execute("ALTER TABLE employee_checkins MODIFY longitude DECIMAL(11, 8) NULL")

    # Create Payments table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS payments (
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
        )
    """)

    # Create Payroll table (for admin payroll management)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS payroll (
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
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
    """)

    payroll_columns_to_add = {
        'allowance_type': "VARCHAR(100) NULL",
        'allowance_reason': "VARCHAR(500) NULL",
        'allowance_manually_updated': "BOOLEAN DEFAULT FALSE",
    }
    for col_name, col_def in payroll_columns_to_add.items():
        cursor.execute(f"SHOW COLUMNS FROM payroll LIKE '{col_name}'")
        if not cursor.fetchone():
            print(f"Migrating: Adding {col_name} to payroll table...")
            cursor.execute(f"ALTER TABLE payroll ADD COLUMN {col_name} {col_def}")
            conn.commit()

    # Create Announcements table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS announcements (
            id INT AUTO_INCREMENT PRIMARY KEY,
            title VARCHAR(255) NOT NULL,
            message TEXT NOT NULL,
            urgency VARCHAR(50) DEFAULT 'info',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)

    # Create Events table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS events (
            id INT AUTO_INCREMENT PRIMARY KEY,
            title VARCHAR(255) NOT NULL,
            event_date DATE NOT NULL,
            event_type VARCHAR(100) DEFAULT 'General',
            dot_color VARCHAR(50) DEFAULT 'bg-primary'
        )
    """)

    # Create Activity table (Step 1)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS activity (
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
        )
    """)

    # Create Notifications table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS notifications (
            id INT AUTO_INCREMENT PRIMARY KEY,
            employee_id INT NULL,
            title VARCHAR(255) NOT NULL,
            message TEXT NOT NULL,
            role VARCHAR(50) DEFAULT 'Employee',
            is_read BOOLEAN DEFAULT FALSE,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (employee_id) REFERENCES employees(id) ON DELETE CASCADE
        )
    """)

    # Create Refresh Tokens table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS refresh_tokens (
            id INT AUTO_INCREMENT PRIMARY KEY,
            user_id INT NOT NULL,
            token VARCHAR(512) NOT NULL,
            expires_at DATETIME NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
            UNIQUE KEY (token)
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
    """)

    # Create Password Resets table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS password_resets (
            id INT AUTO_INCREMENT PRIMARY KEY,
            user_id INT NOT NULL,
            token VARCHAR(256) NOT NULL,
            expires_at DATETIME NOT NULL,
            used BOOLEAN DEFAULT FALSE,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
    """)

    # Create Employee Documents table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS employee_documents (
            id INT AUTO_INCREMENT PRIMARY KEY,
            employee_id INT NOT NULL,
            document_name VARCHAR(100) NOT NULL,
            file_path VARCHAR(500) NOT NULL,
            uploaded_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (employee_id) REFERENCES employees(id) ON DELETE CASCADE,
            UNIQUE KEY unique_employee_document (employee_id, document_name)
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
    """)

    # Create Leads table for Public Chatbot
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS leads (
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
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
    """)
    
    # Create Resignation Requests table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS resignation_requests (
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
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
    """)

    # Keep existing installations compatible with required resignation rejection reasons.
    cursor.execute("SHOW COLUMNS FROM resignation_requests LIKE 'rejection_reason'")
    if not cursor.fetchone():
        cursor.execute("ALTER TABLE resignation_requests ADD COLUMN rejection_reason TEXT NULL")

    cursor.execute("SHOW COLUMNS FROM resignation_requests LIKE 'rejected_date'")
    if not cursor.fetchone():
        cursor.execute("ALTER TABLE resignation_requests ADD COLUMN rejected_date DATE NULL")

    # Insert default admin if table is empty
    cursor.execute("SELECT COUNT(*) as count FROM users")
    if cursor.fetchone()[0] == 0:
        import bcrypt
        
        # Identity logic moved to environment variables for security
        admin_email = Config.ADMIN_EMAIL
        admin_pass  = Config.ADMIN_PASSWORD
        
        if not admin_email or not admin_pass:
            # Prevent starting with weak/no credentials
            print("--- CRITICAL ERROR: ADMIN_EMAIL or ADMIN_PASSWORD not found in .env ---")
            raise ValueError("Environment variables ADMIN_EMAIL and ADMIN_PASSWORD are REQUIRED for initial setup.")

        print(f"--- First-time setup: Creating Admin ({admin_email}) ---")
        admin_hash = bcrypt.hashpw(admin_pass.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')
        
        cursor.execute(
            "INSERT INTO users (username, email, password_hash, role) VALUES (%s, %s, %s, %s)",
            ('admin', admin_email, admin_hash, 'Admin')
        )
        conn.commit()

    # Sync users and employees
    cursor.execute("SELECT id, username, email, role FROM users")
    users = cursor.fetchall()
    for user in users:
        u_id, u_name, u_email, u_role = user
        # Check if employee exists by email
        cursor.execute("SELECT id FROM employees WHERE email = %s", (u_email,))
        emp = cursor.fetchone()
        if not emp:
            # Create employee record
            cursor.execute(
                "INSERT INTO employees (first_name, last_name, email, designation, department) VALUES (%s, %s, %s, %s, %s)",
                (u_name.capitalize(), 'User', u_email, 'Team Member', 'Staff')
            )
            emp_id = cursor.lastrowid
        else:
            emp_id = emp[0]
            
        # Link user to employee
        cursor.execute("UPDATE users SET employee_id = %s WHERE id = %s", (emp_id, u_id))
    
    cursor.execute("SELECT COUNT(*) FROM users")
    user_count = cursor.fetchone()[0]
    print(f"--- Identity System Check: {user_count} Users Verified & Synced ---")
    
    # Enforce Admin role for the primary admin account to prevent accidental overrides
    try:
        admin_email = Config.ADMIN_EMAIL
        cursor.execute("UPDATE users SET role = 'Admin' WHERE username = 'admin' OR email = %s", (admin_email,))
    except Exception as e:
        print(f"--- Warning: Could not enforce Admin role: {e} ---")

    conn.commit()
    cursor.close()
    conn.close()
