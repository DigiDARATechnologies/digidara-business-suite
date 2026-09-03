const express = require('express');
const cors = require('cors');
require('dotenv').config();

const { testConnection, initializeDatabase } = require('./config/db');
const employeeRoutes = require('./routes/employeeRoutes');
const checkInRoutes = require('./routes/checkInRoutes');

const app = express();
const PORT = process.env.PORT || 5000;

// Middleware
app.use(cors()); // Enable CORS for frontend communication
app.use(express.json()); // Parse JSON request bodies
app.use(express.urlencoded({ extended: true })); // Parse URL-encoded data

// Request logging middleware (for development)
app.use((req, res, next) => {
  console.log(`${new Date().toISOString()} - ${req.method} ${req.path}`);
  next();
});

// Health check endpoint
app.get('/api/health', async (req, res) => {
  try {
    const dbConnected = await testConnection();
    res.json({
      success: true,
      message: 'Server is running',
      database: dbConnected ? 'Connected' : 'Disconnected',
      timestamp: new Date().toISOString()
    });
  } catch (error) {
    res.status(500).json({
      success: false,
      message: 'Server health check failed',
      error: error.message
    });
  }
});

// API Routes
app.use('/api/employees', employeeRoutes);
app.use('/api/checkin', checkInRoutes);

// Root endpoint
app.get('/', (req, res) => {
  res.json({
    success: true,
    message: 'DigiDARA People Backend API',
    version: '1.0.0',
    endpoints: {
      health: 'GET /api/health',
      employees: 'GET /api/employees',
      employeeById: 'GET /api/employees/:id',
      createEmployee: 'POST /api/employees',
      updateEmployee: 'PUT /api/employees/:id',
      deleteEmployee: 'DELETE /api/employees/:id',
      stats: 'GET /api/employees/stats',
      checkIn: 'POST /api/checkin',
      todayCheckIn: 'GET /api/checkin/today/:employee_id',
      recentCheckIns: 'GET /api/checkin/recent',
      adminCheckIns: 'GET /api/checkin/admin/checkins'
    }
  });
});

// 404 handler
app.use((req, res) => {
  res.status(404).json({
    success: false,
    message: 'Route not found'
  });
});

// Global error handler
app.use((err, req, res, next) => {
  console.error('Error:', err);
  res.status(err.status || 500).json({
    success: false,
    message: err.message || 'Internal server error',
    ...(process.env.NODE_ENV === 'development' && { stack: err.stack })
  });
});

// Start server
async function startServer() {
  try {
    // Test database connection
    const dbConnected = await testConnection();
    
    if (!dbConnected) {
      console.warn('⚠️  Database connection failed. Server will start but DB operations will fail.');
    }
    
    // Initialize database (create tables if needed)
    await initializeDatabase();
    
    // Start Express server
    app.listen(PORT, () => {
      console.log('\n' + '='.repeat(60));
      console.log(`🚀 DigiDARA People Backend Server`);
      console.log(`📡 Server running on port ${PORT}`);
      console.log(`🌍 Environment: ${process.env.NODE_ENV || 'development'}`);
      console.log(`💾 Database: ${process.env.DB_NAME}`);
      console.log(`🔗 API URL: http://localhost:${PORT}`);
      console.log('='.repeat(60) + '\n');
      console.log('Available Endpoints:');
      console.log('  GET    /api/health           - Health check');
      console.log('  GET    /api/employees        - Get all employees');
      console.log('  GET    /api/employees/:id    - Get employee by ID');
      console.log('  POST   /api/employees        - Create employee');
      console.log('  PUT    /api/employees/:id    - Update employee');
      console.log('  DELETE /api/employees/:id    - Delete employee');
      console.log('  GET    /api/employees/stats  - Get statistics');
      console.log('  POST   /api/checkin          - Create check-in');
      console.log('  GET    /api/checkin/today/:id - Get today\'s check-in status');
      console.log('  GET    /api/checkin/recent   - Get recent check-ins');
      console.log('  GET    /api/checkin/admin/checkins - Get all check-ins (Admin)');
      console.log('='.repeat(60) + '\n');
    });
  } catch (error) {
    console.error('Failed to start server:', error);
    process.exit(1);
  }
}

startServer();
