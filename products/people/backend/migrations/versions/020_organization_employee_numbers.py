"""Add organization-specific employee numbers.

Each organization (tenant) will have its own employee number sequence
starting from 1, rather than sharing a global auto-increment ID.
The existing global 'id' column remains for database relationships.
"""

def upgrade(conn):
    cursor = conn.cursor()
    
    # Add employee_number column if it doesn't exist
    cursor.execute("""
        SELECT 1 FROM information_schema.COLUMNS 
        WHERE TABLE_SCHEMA=DATABASE() AND TABLE_NAME='employees' AND COLUMN_NAME='employee_number'
    """)
    if not cursor.fetchone():
        cursor.execute("""
            ALTER TABLE employees 
            ADD COLUMN employee_number INT NULL AFTER id
        """)
        
        # Add unique constraint to ensure employee_number is unique within each tenant
        cursor.execute("""
            ALTER TABLE employees 
            ADD UNIQUE KEY uq_employee_tenant_number (tenant_id, employee_number)
        """)
        
        # Backfill existing employees with organization-specific numbers
        # For each tenant, assign sequential numbers starting from 1
        cursor.execute("SELECT DISTINCT tenant_id FROM employees ORDER BY tenant_id")
        tenants = cursor.fetchall()
        
        for tenant_row in tenants:
            tenant_id = tenant_row[0]
            # Get employees for this tenant ordered by their global id
            cursor.execute("""
                SELECT id FROM employees 
                WHERE tenant_id = %s 
                ORDER BY id
            """, (tenant_id,))
            employees = cursor.fetchall()
            
            # Assign sequential numbers
            for index, employee_row in enumerate(employees, start=1):
                employee_id = employee_row[0]
                cursor.execute("""
                    UPDATE employees 
                    SET employee_number = %s 
                    WHERE id = %s AND tenant_id = %s
                """, (index, employee_id, tenant_id))
        
        # Make the column NOT NULL after backfill
        cursor.execute("""
            ALTER TABLE employees 
            MODIFY employee_number INT NOT NULL
        """)
        
        # Add index for efficient queries
        cursor.execute("""
            CREATE INDEX idx_employee_tenant_number ON employees(tenant_id, employee_number)
        """)
    
    conn.commit()


def downgrade(conn):
    cursor = conn.cursor()
    
    # Remove the employee_number column (MySQL will automatically drop associated indexes)
    try:
        cursor.execute("ALTER TABLE employees DROP COLUMN employee_number")
    except Exception:
        pass
    
    conn.commit()
