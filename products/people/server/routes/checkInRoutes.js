const express = require('express');
const router = express.Router();
const CheckInController = require('../controllers/checkInController');

/**
 * Check-In Routes
 * Handles GPS-based employee check-in operations
 */

// POST create new check-in
router.post('/', CheckInController.createCheckIn);

// POST checkout active session
router.post('/checkout', CheckInController.checkOut);

// GET all check-ins (Admin)
router.get('/admin/checkins', CheckInController.getAllCheckIns);

// GET today's check-in status for an employee
router.get('/today/:employee_id', CheckInController.getTodayCheckIn);

// GET recent check-ins for dashboard
router.get('/recent', CheckInController.getRecentCheckIns);

module.exports = router;
