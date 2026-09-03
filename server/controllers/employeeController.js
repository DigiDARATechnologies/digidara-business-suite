const EmployeeModel = require('../models/employeeModel');

/**
 * Employee Controller
 * Handles business logic and request/response handling
 */
class EmployeeController {
  /**
   * Get all employees
   * GET /api/employees
   */
  static async getAllEmployees(req, res) {
    try {
      const employees = await EmployeeModel.findAll();
      
      res.json({
        success: true,
        count: employees.length,
        data: employees
      });
    } catch (error) {
      console.error('Error in getAllEmployees:', error);
      res.status(500).json({
        success: false,
        message: 'Failed to fetch employees',
        error: error.message
      });
    }
  }

  /**
   * Get a single employee by ID
   * GET /api/employees/:id
   */
  static async getEmployee(req, res) {
    try {
      const employee = await EmployeeModel.findById(req.params.id);
      
      if (!employee) {
        return res.status(404).json({
          success: false,
          message: 'Employee not found'
        });
      }
      
      res.json({
        success: true,
        data: employee
      });
    } catch (error) {
      console.error('Error in getEmployee:', error);
      res.status(500).json({
        success: false,
        message: 'Failed to fetch employee',
        error: error.message
      });
    }
  }

  /**
   * Create a new employee
   * POST /api/employees
   */
  static async createEmployee(req, res) {
    try {
      const employee = await EmployeeModel.create(req.body);
      
      res.status(201).json({
        success: true,
        message: 'Employee created successfully',
        data: employee
      });
    } catch (error) {
      console.error('Error in createEmployee:', error);
      
      // Handle duplicate email error
      if (error.message.includes('already exists')) {
        return res.status(400).json({
          success: false,
          message: error.message
        });
      }
      
      res.status(400).json({
        success: false,
        message: 'Failed to create employee',
        error: error.message
      });
    }
  }

  /**
   * Update an employee
   * PUT /api/employees/:id
   */
  static async updateEmployee(req, res) {
    try {
      const employee = await EmployeeModel.update(req.params.id, req.body);
      
      if (!employee) {
        return res.status(404).json({
          success: false,
          message: 'Employee not found'
        });
      }
      
      res.json({
        success: true,
        message: 'Employee updated successfully',
        data: employee
      });
    } catch (error) {
      console.error('Error in updateEmployee:', error);
      
      // Handle duplicate email error
      if (error.message.includes('already exists')) {
        return res.status(400).json({
          success: false,
          message: error.message
        });
      }
      
      res.status(400).json({
        success: false,
        message: 'Failed to update employee',
        error: error.message
      });
    }
  }

  /**
   * Delete an employee
   * DELETE /api/employees/:id
   */
  static async deleteEmployee(req, res) {
    try {
      const deleted = await EmployeeModel.delete(req.params.id);
      
      if (!deleted) {
        return res.status(404).json({
          success: false,
          message: 'Employee not found'
        });
      }
      
      res.json({
        success: true,
        message: 'Employee deleted successfully'
      });
    } catch (error) {
      console.error('Error in deleteEmployee:', error);
      res.status(500).json({
        success: false,
        message: 'Failed to delete employee',
        error: error.message
      });
    }
  }

  /**
   * Get employee statistics
   * GET /api/employees/stats
   */
  static async getStats(req, res) {
    try {
      const stats = await EmployeeModel.getStats();
      
      res.json({
        success: true,
        data: stats
      });
    } catch (error) {
      console.error('Error in getStats:', error);
      res.status(500).json({
        success: false,
        message: 'Failed to fetch statistics',
        error: error.message
      });
    }
  }
}

module.exports = EmployeeController;
