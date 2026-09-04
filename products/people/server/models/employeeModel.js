const { pool } = require('../config/db');

/**
 * Employee Model
 * Handles all database operations for employees
 */
class EmployeeModel {
  /**
   * Get all employees from database
   * @returns {Promise<Array>} Array of employees
   */
  static async findAll() {
    try {
      const [rows] = await pool.query(
        'SELECT * FROM employees ORDER BY created_at DESC'
      );
      return rows;
    } catch (error) {
      throw new Error(`Error fetching employees: ${error.message}`);
    }
  }

  /**
   * Get a single employee by ID
   * @param {number} id - Employee ID
   * @returns {Promise<Object|null>} Employee object or null
   */
  static async findById(id) {
    try {
      const [rows] = await pool.query(
        'SELECT * FROM employees WHERE id = ?',
        [id]
      );
      return rows[0] || null;
    } catch (error) {
      throw new Error(`Error fetching employee: ${error.message}`);
    }
  }

  /**
   * Get employee by email
   * @param {string} email - Employee email
   * @returns {Promise<Object|null>} Employee object or null
   */
  static async findByEmail(email) {
    try {
      const [rows] = await pool.query(
        'SELECT * FROM employees WHERE email = ?',
        [email]
      );
      return rows[0] || null;
    } catch (error) {
      throw new Error(`Error fetching employee by email: ${error.message}`);
    }
  }

  /**
   * Create a new employee
   * @param {Object} employeeData - Employee data
   * @returns {Promise<Object>} Created employee
   */
  static async create(employeeData) {
    const { name, email, department, role, salary, joining_date, status } = employeeData;
    
    try {
      const [result] = await pool.query(
        `INSERT INTO employees (name, email, department, role, salary, joining_date, status) 
         VALUES (?, ?, ?, ?, ?, ?, ?)`,
        [name, email, department, role, salary, joining_date, status || 'Active']
      );
      
      // Fetch the created employee
      const employee = await this.findById(result.insertId);
      return employee;
    } catch (error) {
      if (error.code === 'ER_DUP_ENTRY') {
        throw new Error('Employee with this email already exists');
      }
      throw new Error(`Error creating employee: ${error.message}`);
    }
  }

  /**
   * Update an existing employee
   * @param {number} id - Employee ID
   * @param {Object} employeeData - Updated employee data (partial update supported)
   * @returns {Promise<Object|null>} Updated employee or null
   */
  static async update(id, employeeData) {
    try {
      // First, get the existing employee data
      const existing = await this.findById(id);
      if (!existing) {
        return null;
      }
      
      // Merge existing data with new data (only update provided fields)
      const updatedData = {
        name: employeeData.name !== undefined ? employeeData.name : existing.name,
        email: employeeData.email !== undefined ? employeeData.email : existing.email,
        department: employeeData.department !== undefined ? employeeData.department : existing.department,
        role: employeeData.role !== undefined ? employeeData.role : existing.role,
        salary: employeeData.salary !== undefined ? employeeData.salary : existing.salary,
        joining_date: employeeData.joining_date !== undefined ? employeeData.joining_date : existing.joining_date,
        status: employeeData.status !== undefined ? employeeData.status : existing.status
      };
      
      const [result] = await pool.query(
        `UPDATE employees 
         SET name = ?, email = ?, department = ?, role = ?, salary = ?, 
             joining_date = ?, status = ? 
         WHERE id = ?`,
        [updatedData.name, updatedData.email, updatedData.department, updatedData.role, 
         updatedData.salary, updatedData.joining_date, updatedData.status, id]
      );
      
      if (result.affectedRows === 0) {
        return null;
      }
      
      // Fetch the updated employee
      const employee = await this.findById(id);
      return employee;
    } catch (error) {
      if (error.code === 'ER_DUP_ENTRY') {
        throw new Error('Employee with this email already exists');
      }
      throw new Error(`Error updating employee: ${error.message}`);
    }
  }

  /**
   * Delete an employee
   * @param {number} id - Employee ID
   * @returns {Promise<boolean>} True if deleted, false otherwise
   */
  static async delete(id) {
    try {
      const [result] = await pool.query(
        'DELETE FROM employees WHERE id = ?',
        [id]
      );
      return result.affectedRows > 0;
    } catch (error) {
      throw new Error(`Error deleting employee: ${error.message}`);
    }
  }

  /**
   * Get employee statistics
   * @returns {Promise<Object>} Employee statistics
   */
  static async getStats() {
    try {
      const [totalRows] = await pool.query('SELECT COUNT(*) as total FROM employees');
      const [activeRows] = await pool.query("SELECT COUNT(*) as active FROM employees WHERE status = 'Active'");
      const [inactiveRows] = await pool.query("SELECT COUNT(*) as inactive FROM employees WHERE status != 'Active'");
      
      return {
        total: totalRows[0].total,
        active: activeRows[0].active,
        inactive: inactiveRows[0].inactive
      };
    } catch (error) {
      throw new Error(`Error fetching stats: ${error.message}`);
    }
  }
}

module.exports = EmployeeModel;
