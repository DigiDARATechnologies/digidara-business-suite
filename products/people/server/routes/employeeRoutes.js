const express = require('express');
const router = express.Router();
const EmployeeController = require('../controllers/employeeController');

/**
 * Employee Routes
 * All routes are prefixed with /api/employees
 */

// GET all employees
router.get('/', EmployeeController.getAllEmployees);

// GET employee statistics
router.get('/stats', EmployeeController.getStats);

// GET single employee by ID
router.get('/:id', EmployeeController.getEmployee);

// POST create new employee
router.post('/', EmployeeController.createEmployee);

// PUT update existing employee
router.put('/:id', EmployeeController.updateEmployee);

// DELETE employee
router.delete('/:id', EmployeeController.deleteEmployee);

module.exports = router;
