// middleware/errorMiddleware.js
// PURPOSE: A centralized error handler. Instead of each controller handling errors individually,
// all errors flow here. This keeps controllers clean and ensures consistent error responses.

const errorMiddleware = (err, req, res, next) => {
  if (err.type === 'entity.too.large') return res.status(413).json({ message: 'Uploaded document exceeds the configured size limit.' });
  // Default to 500 (Internal Server Error) unless a statusCode was set on the error
  const statusCode = err.statusCode || (res.statusCode && res.statusCode !== 200 ? res.statusCode : 500);

  // ── Sequelize Validation Errors ──
  // These happen when data doesn't pass model-level rules (e.g. allowNull: false)
  if (err.name === 'SequelizeValidationError') {
    const errorMessages = err.errors.map((item) => item.message).join(', ');
    return res.status(400).json({
      message: `Validation failed: ${errorMessages}`,
      errors: process.env.NODE_ENV === 'development' ? err.errors.map((item) => item.message) : undefined,
    });
  }

  // ── Sequelize Unique Constraint Errors ──
  // These happen when a duplicate value is inserted into a unique field (e.g. email)
  if (err.name === 'SequelizeUniqueConstraintError') {
    return res.status(409).json({
      message: 'A record with these details already exists.',
    });
  }

  // ── JWT Errors ──
  if (err.name === 'JsonWebTokenError') {
    return res.status(401).json({ message: 'Invalid token. Please log in again.' });
  }

  if (err.name === 'TokenExpiredError') {
    return res.status(401).json({ message: 'Token expired. Please log in again.' });
  }

  // ── Generic Fallback ──
  
  if (err.name === 'EntitlementLimitError') {
    return res.status(429).json({
      success: false,
      code: 'ENTITLEMENT_LIMIT_REACHED',
      feature: err.featureKey,
      message: err.message
    });
  }
  const safeMessage = statusCode >= 500 && process.env.NODE_ENV === 'production'
    ? 'An unexpected server error occurred.'
    : err.message || 'An unexpected server error occurred.';

  if (statusCode >= 500) console.error('request_error', { method: req.method, path: req.path, name: err.name, message: err.message });

  res.status(statusCode).json({
    message: safeMessage,
    // Include stack trace only for server errors (5xx) in development mode
    ...(statusCode >= 500 && process.env.NODE_ENV === 'development' ? { stack: err.stack } : {}),
  });
};

export default errorMiddleware;
