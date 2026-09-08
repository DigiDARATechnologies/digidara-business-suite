import express from 'express';
import { getAuditLog, listAuditLogs } from '../../controllers/audit/auditController.js';
import { authorizeRoles, protect } from '../../middleware/authMiddleware.js';
import { USER_ROLES } from '../../models/User.js';
const router = express.Router();
router.use(protect, authorizeRoles(USER_ROLES.ADMIN));
router.get('/', listAuditLogs);
router.get('/:id', getAuditLog);
export default router;
