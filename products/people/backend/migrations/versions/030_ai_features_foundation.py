"""AI Foundation: Additive tables for Morning Executive Briefings, Candidate Resume Evaluations, Flight-Risk Scoring, and Performance Review Drafts.

All tables strictly enforce multi-tenant foreign keys and index scoping.
"""


def upgrade(conn):
    cursor = conn.cursor()
    try:
        # 1. Persistent Daily Morning Executive Briefings
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS ai_daily_briefings (
                id BIGINT AUTO_INCREMENT PRIMARY KEY,
                tenant_id BIGINT NOT NULL,
                briefing_date DATE NOT NULL,
                headline VARCHAR(255) NOT NULL,
                attendance_summary JSON NOT NULL,
                leave_summary JSON NOT NULL,
                payroll_summary JSON NOT NULL,
                workforce_summary JSON NOT NULL,
                ai_narrative TEXT NOT NULL,
                recommendations JSON NOT NULL,
                delivered_channels JSON NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                UNIQUE KEY uk_tenant_briefing_date (tenant_id, briefing_date),
                INDEX idx_briefing_tenant_date (tenant_id, briefing_date DESC),
                CONSTRAINT fk_briefing_tenant FOREIGN KEY (tenant_id) REFERENCES tenants(id) ON DELETE CASCADE
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
        """)

        # 2. Recruitment Candidate Resumes & AI Skill Match Evaluations
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS ai_candidate_evaluations (
                id BIGINT AUTO_INCREMENT PRIMARY KEY,
                tenant_id BIGINT NOT NULL,
                candidate_name VARCHAR(150) NOT NULL,
                candidate_email VARCHAR(150) NULL,
                candidate_phone VARCHAR(50) NULL,
                file_storage_key VARCHAR(512) NOT NULL,
                job_title VARCHAR(150) NOT NULL,
                job_description TEXT NOT NULL,
                extracted_skills JSON NOT NULL,
                extracted_experience JSON NOT NULL,
                extracted_education JSON NOT NULL,
                match_percentage INT NOT NULL,
                matched_skills JSON NOT NULL,
                missing_skills JSON NOT NULL,
                evaluation_summary TEXT NOT NULL,
                created_by_user_id INT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                INDEX idx_candidate_tenant (tenant_id, created_at DESC),
                CONSTRAINT fk_candidate_tenant FOREIGN KEY (tenant_id) REFERENCES tenants(id) ON DELETE CASCADE
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
        """)

        # 3. Employee Retention & Flight-Risk Indicators
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS ai_flight_risk_evaluations (
                id BIGINT AUTO_INCREMENT PRIMARY KEY,
                tenant_id BIGINT NOT NULL,
                employee_id INT NOT NULL,
                evaluation_date DATE NOT NULL,
                risk_level ENUM('LOW', 'MEDIUM', 'HIGH', 'INSUFFICIENT_DATA') NOT NULL,
                contributing_signals JSON NOT NULL,
                recommended_actions JSON NOT NULL,
                confidence_score DECIMAL(3,2) NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                UNIQUE KEY uk_emp_risk_date (tenant_id, employee_id, evaluation_date),
                INDEX idx_risk_tenant (tenant_id, risk_level, evaluation_date DESC),
                CONSTRAINT fk_risk_tenant FOREIGN KEY (tenant_id) REFERENCES tenants(id) ON DELETE CASCADE,
                CONSTRAINT fk_risk_employee FOREIGN KEY (employee_id) REFERENCES employees(id) ON DELETE CASCADE
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
        """)

        # 4. AI Performance Review & Appraisal Drafts
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS ai_performance_drafts (
                id BIGINT AUTO_INCREMENT PRIMARY KEY,
                tenant_id BIGINT NOT NULL,
                employee_id INT NOT NULL,
                review_period_start DATE NOT NULL,
                review_period_end DATE NOT NULL,
                performance_summary TEXT NOT NULL,
                achievements JSON NOT NULL,
                strengths JSON NOT NULL,
                improvement_areas JSON NOT NULL,
                draft_appraisal_comments TEXT NOT NULL,
                status ENUM('DRAFT', 'REVIEWED', 'APPROVED') NOT NULL DEFAULT 'DRAFT',
                created_by_user_id INT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                INDEX idx_perf_tenant_emp (tenant_id, employee_id, created_at DESC),
                CONSTRAINT fk_perf_tenant FOREIGN KEY (tenant_id) REFERENCES tenants(id) ON DELETE CASCADE,
                CONSTRAINT fk_perf_employee FOREIGN KEY (employee_id) REFERENCES employees(id) ON DELETE CASCADE
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
        """)

        conn.commit()
    finally:
        cursor.close()
