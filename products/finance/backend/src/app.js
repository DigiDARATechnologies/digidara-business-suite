import express from 'express';
import cors from 'cors';
import morgan from 'morgan';
import dotenv from 'dotenv';
import path from 'path';
import { fileURLToPath } from 'url';
import cookieParser from 'cookie-parser';
import sequelize from './config/db.js';
import requestId from './middleware/requestId.js';

// Load environment variables from the backend directory, regardless of where
// the server command was invoked from.
dotenv.config({ path: path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../.env') });

// Initialize the Express app
const app = express();
if (process.env.TRUST_PROXY === 'true') app.set('trust proxy', 1);
const developmentOrigins = ['http://localhost:5173', 'http://127.0.0.1:5173'];
const allowedOrigins = String(process.env.CORS_ORIGINS || '')
  .split(',')
  .map((origin) => origin.trim().replace(/\/$/, ''))
  .filter(Boolean);
const corsOrigins = allowedOrigins.length ? allowedOrigins : developmentOrigins;
const isDevelopment = process.env.NODE_ENV !== 'production';
const localDevelopmentOrigin = /^https?:\/\/(localhost|127\.0\.0\.1):\d+$/;

const isOriginAllowed = (origin) => {
  if (!origin) return true;

  const normalizedOrigin = origin.replace(/\/$/, '');
  return corsOrigins.includes(normalizedOrigin)
    || (isDevelopment && localDevelopmentOrigin.test(normalizedOrigin));
};

// --- Middleware Configuration ---
app.disable('x-powered-by');
app.use(requestId);
app.use((req, res, next) => {
  res.set({
    'X-Content-Type-Options': 'nosniff',
    'X-Frame-Options': 'DENY',
    'Referrer-Policy': 'no-referrer',
    'Permissions-Policy': 'camera=(), microphone=(), geolocation=()',
  });
  if (process.env.NODE_ENV === 'production') res.set('Strict-Transport-Security', 'max-age=31536000; includeSubDomains');
  if (req.path.startsWith('/api/auth')) res.set('Cache-Control', 'no-store');
  next();
});

app.use(express.json({
  limit: '3mb',
  verify: (req, res, buf) => {
    req.rawBody = buf;
  }
}));

// Allow browser requests only from configured frontend origins.
app.use(cors({
  origin: (origin, callback) => {
    if (isOriginAllowed(origin)) return callback(null, true);
    const error = new Error('Origin is not allowed by CORS.');
    error.statusCode = 403;
    return callback(error);
  },
  methods: ['GET', 'POST', 'PUT', 'PATCH', 'DELETE', 'OPTIONS'],
  allowedHeaders: ['Content-Type', 'Authorization', 'Idempotency-Key', 'X-File-Name'],
  credentials: true,
}));

// Enable cookie parsing so req.cookies is populated
app.use(cookieParser());

// morgan("dev"): Logs HTTP requests to the console in a concise "dev" format, helpful for debugging.
app.use(morgan('dev'));

// --- Import Routes ---
import studentRoutes from './routes/students/studentRoutes.js';
import clientRoutes from './routes/clients/clientRoutes.js';
import invoiceRoutes from './routes/invoices/invoiceRoutes.js';
import expenseRoutes from './routes/expenses/expenseRoutes.js';
import authRoutes from './routes/auth/authRoutes.js';
import reportRoutes from './routes/reports/reportRoutes.js';
import settingsRoutes from './routes/settings/settingsRoutes.js';
import chatbotRoutes from './routes/ai/chatbotRoutes.js';
import aiInsightsRoutes from './routes/ai/aiInsightsRoutes.js';
import aiReportRoutes from './routes/ai/aiReportRoutes.js';
import paymentRoutes from './routes/payments/paymentRoutes.js';
import paymentMatchRoutes from './routes/payments/paymentMatchRoutes.js';
import paymentReminderRoutes from './routes/payments/paymentReminderRoutes.js';
import adminUserRoutes from './routes/admin/adminUserRoutes.js';
import auditRoutes from './routes/audit/auditRoutes.js';
import projectRoutes from './routes/projects/projectRoutes.js';
import notificationRoutes from './routes/notifications/notificationRoutes.js';
import expenseExtractionRoutes from './routes/expenses/expenseExtractionRoutes.js';
import subscriptionRoutes from './routes/subscriptions/subscriptionRoutes.js';
import { contractDocumentRouter, contractRouter } from './routes/contracts/contractRoutes.js';
import teamRoutes from './routes/team/teamRoutes.js';
import saasRoutes from './routes/saas/saasRoutes.js';
import billingRoutes from './routes/billing/billingRoutes.js';
import { protect } from './middleware/authMiddleware.js';

// --- Import Error Middleware ---
import errorMiddleware from './middleware/errorMiddleware.js';

// --- Routes ---
// Test Route to ensure the server is responding
app.get('/', (req, res) => {
  res.json({ message: "DigiDARA Finance Backend Running" });
});

app.get('/api/health', async (req, res) => {
  try {
    await sequelize.authenticate();
    return res.status(200).json({ status: 'ok', database: 'up' });
  } catch (error) {
    return res.status(503).json({ status: 'unhealthy', database: 'down' });
  }
});

// API Routes
app.use('/api', (req, res, next) => {
  if (
    req.path.startsWith('/auth/') ||
    req.path.startsWith('/team/invitations/verify') ||
    req.path.startsWith('/team/invitations/accept') ||
    req.path.startsWith('/saas/plans') ||
    req.path.startsWith('/billing/webhook') ||
    req.path === '/health'
  ) return next();
  return protect(req, res, next);
});
app.use('/api/students', studentRoutes);
app.use('/api/clients', clientRoutes);
app.use('/api/invoices', invoiceRoutes);
app.use('/api/expenses', expenseRoutes);
app.use('/api/projects', projectRoutes);
app.use('/api/auth', authRoutes);
app.use('/api/team', teamRoutes);
app.use('/api/reports', reportRoutes);
app.use('/api/settings', settingsRoutes);
app.use('/api/chatbot', chatbotRoutes);
app.use('/api/ai-insights', aiInsightsRoutes);
app.use('/api/ai-insights', aiReportRoutes);
app.use('/api/payments', paymentRoutes);
app.use('/api/payment-matches', paymentMatchRoutes);
app.use('/api/payment-reminders', paymentReminderRoutes);
app.use('/api/admin', adminUserRoutes);
app.use('/api/audit', auditRoutes);
app.use('/api/notifications', notificationRoutes);
app.use('/api/expense-extractions', expenseExtractionRoutes);
app.use('/api/subscriptions', subscriptionRoutes);
app.use('/api/contracts', contractRouter);
app.use('/api/contract-documents', contractDocumentRouter);
app.use('/api/saas', saasRoutes);
app.use('/api/billing', billingRoutes);

// Catch-all for undefined API routes to return a 404 JSON instead of HTML
app.use('/api', (req, res, next) => {
  const error = new Error(`API route not found: ${req.method} ${req.originalUrl}`);
  error.statusCode = 404;
  next(error);
});

// --- Centralized Error Handler ---
// MUST be registered AFTER all routes. Express detects it as an error handler
// because it has 4 arguments (err, req, res, next).
app.use(errorMiddleware);

// Export the configured app so it can be used by server.js
export default app;
