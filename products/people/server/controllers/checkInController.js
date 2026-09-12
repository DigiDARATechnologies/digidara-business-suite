const { pool } = require('../config/db');

/**
 * Check-In Controller
 * Handles GPS-based employee check-in operations
 */
class CheckInController {
  /**
   * Create a new check-in record
   * POST /api/checkin
   */
  static async createCheckIn(req, res) {
    try {
      const { employee_id, latitude, longitude } = req.body;

      if (!employee_id || !latitude || !longitude) {
        return res.status(400).json({ success: false, message: 'Employee ID, latitude, and longitude are required' });
      }

      const [employeeRows] = await pool.query('SELECT id, name FROM employees WHERE id = ?', [employee_id]);
      if (employeeRows.length === 0) {
        return res.status(404).json({ success: false, message: 'Employee not found' });
      }

      const today = new Date().toISOString().split('T')[0];
      const [todaySessions] = await pool.query(
        `SELECT id, checkout_time, session_number FROM employee_checkins 
         WHERE employee_id = ? AND DATE(checkin_time) = ? ORDER BY checkin_time ASC`,
        [employee_id, today]
      );

      // Check if there is an active session
      const hasActiveSession = todaySessions.some(s => s.checkout_time === null);
      if (hasActiveSession) {
        return res.status(400).json({
          success: false,
          message: 'You have an active session. Please check out first.',
          alreadyCheckedIn: true
        });
      }

      const sessionsUsed = todaySessions.length;
      const MAX_SESSIONS = 3;

      if (sessionsUsed >= MAX_SESSIONS) {
        return res.status(400).json({
          success: false,
          message: 'Maximum sessions reached for today.',
          maxSessionsReached: true
        });
      }

      const sessionNumber = sessionsUsed + 1;

      const [result] = await pool.query(
        `INSERT INTO employee_checkins (employee_id, latitude, longitude, session_number, status)
         VALUES (?, ?, ?, ?, 'Checked In')`,
        [employee_id, latitude, longitude, sessionNumber]
      );

      const [newCheckIn] = await pool.query(`SELECT * FROM employee_checkins WHERE id = ?`, [result.insertId]);

      res.status(201).json({
        success: true,
        message: 'Check-In Successful',
        data: newCheckIn[0],
        employeeName: employeeRows[0].name,
        sessionNumber,
        sessionsRemaining: MAX_SESSIONS - sessionNumber
      });

    } catch (error) {
      console.error('Error in createCheckIn:', error);
      res.status(500).json({ success: false, message: 'Failed to create check-in record', error: error.message });
    }
  }

  /**
   * Check out an active session
   * POST /api/checkout
   */
  static async checkOut(req, res) {
    try {
      const { employee_id } = req.body;
      if (!employee_id) return res.status(400).json({ success: false, message: 'Employee ID required' });

      const today = new Date().toISOString().split('T')[0];
      // Find the active session for today
      const [activeSessions] = await pool.query(
        `SELECT id, session_number FROM employee_checkins 
         WHERE employee_id = ? AND DATE(checkin_time) = ? AND checkout_time IS NULL
         ORDER BY id DESC LIMIT 1`,
        [employee_id, today]
      );

      if (activeSessions.length === 0) {
        return res.status(400).json({ success: false, message: 'No active session found to check out.' });
      }

      const activeSession = activeSessions[0];

      await pool.query(
        `UPDATE employee_checkins SET checkout_time = CURRENT_TIMESTAMP, status = 'Checked Out' WHERE id = ?`,
        [activeSession.id]
      );

      // Get count to determine remaining sessions
      const [allSessions] = await pool.query(
        `SELECT id FROM employee_checkins WHERE employee_id = ? AND DATE(checkin_time) = ?`,
        [employee_id, today]
      );
      const MAX_SESSIONS = 3;

      res.json({
        success: true,
        message: 'Check-Out Successful',
        sessionNumber: activeSession.session_number,
        sessionsRemaining: MAX_SESSIONS - allSessions.length
      });
    } catch (error) {
      console.error('Error in checkOut:', error);
      res.status(500).json({ success: false, message: 'Failed to record checkout', error: error.message });
    }
  }

  /**
   * Get all check-in records (Admin)
   * GET /api/admin/checkins
   */
  static async getAllCheckIns(req, res) {
    try {
      const query = `
        SELECT 
          e.name AS employee_name,
          e.id AS employee_id,
          ec.id AS checkin_id,
          ec.checkin_time,
          ec.latitude,
          ec.longitude,
          ec.status
        FROM employee_checkins ec
        JOIN employees e ON e.id = ec.employee_id
        ORDER BY ec.checkin_time DESC
      `;

      const [results] = await pool.query(query);

      res.json({
        success: true,
        count: results.length,
        data: results
      });

    } catch (error) {
      console.error('Error in getAllCheckIns:', error);
      res.status(500).json({
        success: false,
        message: 'Failed to fetch check-in records',
        error: error.message
      });
    }
  }

  /**
   * Get today's check-in status for an employee
   * GET /api/checkin/today/:employee_id
   */
  static async getTodayCheckIn(req, res) {
    try {
      const { employee_id } = req.params;
      const today = new Date().toISOString().split('T')[0];

      const query = `
        SELECT * FROM employee_checkins
        WHERE employee_id = ? AND DATE(checkin_time) = ?
        ORDER BY checkin_time ASC
      `;

      const [results] = await pool.query(query, [employee_id, today]);
      
      const MAX_SESSIONS = 3;
      const sessionsUsed = results.length;
      const checkedIn = results.some(r => r.checkout_time === null);

      res.json({
        success: true,
        checkedIn,
        sessions: results,
        sessionsUsed,
        sessionsRemaining: MAX_SESSIONS - sessionsUsed,
        data: results.length > 0 ? results[results.length - 1] : null
      });

    } catch (error) {
      console.error('Error in getTodayCheckIn:', error);
      res.status(500).json({
        success: false,
        message: 'Failed to fetch today\'s check-in status',
        error: error.message
      });
    }
  }

  /**
   * Get recent check-ins for dashboard
   * GET /api/checkin/recent
   */
  static async getRecentCheckIns(req, res) {
    try {
      const query = `
        SELECT 
          e.name AS employee_name,
          e.id AS employee_id,
          ec.checkin_time,
          ec.latitude,
          ec.longitude,
          ec.status
        FROM employee_checkins ec
        JOIN employees e ON e.id = ec.employee_id
        WHERE DATE(ec.checkin_time) = CURDATE()
        ORDER BY ec.checkin_time DESC
        LIMIT 10
      `;

      const [results] = await pool.query(query);

      res.json({
        success: true,
        count: results.length,
        data: results
      });

    } catch (error) {
      console.error('Error in getRecentCheckIns:', error);
      res.status(500).json({
        success: false,
        message: 'Failed to fetch recent check-ins',
        error: error.message
      });
    }
  }
}

module.exports = CheckInController;
