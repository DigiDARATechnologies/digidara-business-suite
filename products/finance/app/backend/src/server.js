import app from './app.js';
import sequelize, { connectDB } from './config/db.js';

// Import all models to ensure they are registered with Sequelize before syncing
import './models/Student.js';
import './models/Client.js';
import './models/Invoice.js';
import './models/InvoiceItem.js';
import './models/Expense.js';
import './models/User.js';
import './models/CompanyProfile.js';
import './models/Account.js'; 
import './models/JournalEntry.js';
import './models/JournalLine.js';
import './models/AuditLog.js';
import './models/Session.js';
import './models/Project.js';
import './models/associations.js';
import seedDefaultAdmin from './utils/seedDefaultAdmin.js';
import { validateEnvironment } from './config/validateEnv.js';
import { assertNoPendingMigrations } from './config/migrations.js';
import { initPaymentReminderScheduler, stopPaymentReminderScheduler } from './services/payments/paymentReminderScheduler.js';

// Define the port for the server to listen on.
const PORT = process.env.PORT || 5000;
let httpServer = null;
let shuttingDown = false;

// Connect to MySQL and start the server
const startServer = async () => {
  try {
    validateEnvironment();
    await connectDB();

    await assertNoPendingMigrations(sequelize);
    console.log('Database migration status verified');
    await seedDefaultAdmin();
    
    // Start the Express server
    httpServer = app.listen(PORT, () => {
      console.log(`Server is running on port ${PORT}`);
      initPaymentReminderScheduler();
    });
  } catch (error) {
    console.error('Backend startup failed:', error.message);
    process.exitCode = 1;
  }
};

const shutdown = async (signal) => {
  if (shuttingDown) return;
  shuttingDown = true;
  console.log(`Received ${signal}. Shutting down gracefully...`);
  stopPaymentReminderScheduler();

  if (httpServer) await new Promise((resolve) => httpServer.close(resolve));
  await sequelize.close();
  console.log('Shutdown complete.');
  process.exit(0);
};

process.once('SIGTERM', () => shutdown('SIGTERM'));
process.once('SIGINT', () => shutdown('SIGINT'));

startServer();
