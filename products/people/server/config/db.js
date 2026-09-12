const mysql = require('mysql2/promise');
require('dotenv').config();

// Create connection pool for better performance
const pool = mysql.createPool({
  host: process.env.DB_HOST,
  user: process.env.DB_USER,
  password: process.env.DB_PASSWORD,
  database: process.env.DB_NAME,
  port: process.env.DB_PORT || 3306,
  waitForConnections: true,
  connectionLimit: 10,
  queueLimit: 0
});

// Test database connection
async function testConnection() {
  try {
    const connection = await pool.getConnection();
    console.log('✅ Database connected successfully!');
    connection.release();
    return true;
  } catch (error) {
    console.error('❌ Database connection failed:', error.message);
    return false;
  }
}

// Initialize database - create table if not exists
async function initializeDatabase() {
  try {
    const connection = await pool.getConnection();
    
    // Create employees table
    const createTableQuery = `
      CREATE TABLE IF NOT EXISTS employees (
        id INT AUTO_INCREMENT PRIMARY KEY,
        name VARCHAR(255) NOT NULL,
        email VARCHAR(255) UNIQUE NOT NULL,
        department VARCHAR(100) NOT NULL,
        role VARCHAR(100) NOT NULL,
        salary INT NOT NULL,
        joining_date DATE NOT NULL,
        status VARCHAR(50) DEFAULT 'Active',
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
        INDEX idx_email (email),
        INDEX idx_department (department),
        INDEX idx_status (status)
      ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
    `;
    
    await connection.query(createTableQuery);
    console.log('✅ Employees table created/verified successfully!');
    
    // Create employee_checkins table for GPS-based check-in system
    const createCheckInsTable = `
      CREATE TABLE IF NOT EXISTS employee_checkins (
        id INT AUTO_INCREMENT PRIMARY KEY,
        employee_id INT NOT NULL,
        checkin_time DATETIME DEFAULT CURRENT_TIMESTAMP,
        checkout_time DATETIME NULL,
        session_number INT DEFAULT 1,
        latitude DECIMAL(10,8),
        longitude DECIMAL(11,8),
        status VARCHAR(20) DEFAULT 'Checked In',
        FOREIGN KEY (employee_id) REFERENCES employees(id) ON DELETE CASCADE,
        INDEX idx_employee_id (employee_id),
        INDEX idx_checkin_time (checkin_time),
        INDEX idx_status (status)
      ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
    `;
    
    await connection.query(createCheckInsTable);
    console.log('✅ Employee Check-ins table created/verified successfully!');
    
    // Insert sample data if table is empty
    const [rows] = await connection.query('SELECT COUNT(*) as count FROM employees');
    
    if (rows[0].count === 0) {
      console.log('📝 Inserting sample employee data...');
      
      const sampleEmployees = [
        ['John Doe', 'john.doe@company.com', 'Engineering', 'Software Engineer', 75000, '2023-01-15', 'Active'],
        ['Jane Smith', 'jane.smith@company.com', 'Marketing', 'Marketing Manager', 85000, '2022-06-20', 'Active'],
        ['Robert Johnson', 'robert.johnson@company.com', 'Sales', 'Sales Executive', 65000, '2023-03-10', 'Active'],
        ['Emily Davis', 'emily.davis@company.com', 'HR', 'HR Specialist', 60000, '2023-02-01', 'Active'],
        ['Michael Brown', 'michael.brown@company.com', 'Engineering', 'Senior Developer', 95000, '2021-09-05', 'Active'],
        ['Sarah Wilson', 'sarah.wilson@company.com', 'Finance', 'Accountant', 70000, '2022-11-15', 'Active'],
        ['David Lee', 'david.lee@company.com', 'Engineering', 'DevOps Engineer', 80000, '2023-04-01', 'Active'],
        ['Lisa Anderson', 'lisa.anderson@company.com', 'Customer Support', 'Support Lead', 55000, '2023-05-20', 'Active']
      ];
      
      const insertQuery = `
        INSERT INTO employees (name, email, department, role, salary, joining_date, status)
        VALUES ?
      `;
      
      await connection.query(insertQuery, [sampleEmployees]);
      console.log('✅ Sample employee data inserted successfully!');
    }
    
    connection.release();
    return true;
  } catch (error) {
    console.error('❌ Database initialization failed:', error.message);
    return false;
  }
}

// Setup database (for initial setup)
async function setupDatabase() {
  try {
    // First connect without database to create it if needed
    const connection = await mysql.createConnection({
      host: process.env.DB_HOST,
      user: process.env.DB_USER,
      password: process.env.DB_PASSWORD,
      port: process.env.DB_PORT || 3306
    });
    
    // Create database if not exists
    await connection.query(`CREATE DATABASE IF NOT EXISTS ${process.env.DB_NAME}`);
    console.log(`✅ Database '${process.env.DB_NAME}' created/verified!`);
    
    await connection.connect();
    await connection.changeUser({ database: process.env.DB_NAME });
    
    // Release the connection back to pool
    connection.end();
    
    // Now initialize the tables
    await initializeDatabase();
    
    console.log('\n🎉 Database setup completed successfully!\n');
  } catch (error) {
    console.error('\n❌ Database setup failed:', error.message);
    console.error('\nPlease ensure:');
    console.error('1. MySQL server is running');
    console.error('2. Database credentials in .env are correct');
    console.error('3. You have proper permissions\n');
    process.exit(1);
  }
}

module.exports = {
  pool,
  testConnection,
  initializeDatabase,
  setupDatabase
};
