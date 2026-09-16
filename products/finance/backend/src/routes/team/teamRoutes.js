import express from 'express';
import { acceptInvite, getInvitations, inviteUser, resendInvite, revokeInvite, verifyInvite } from '../../controllers/team/teamInvitationController.js';
import { authorizeRoles, protect } from '../../middleware/authMiddleware.js';
import { authRateLimit } from '../../middleware/rateLimit.js';
import { requireEntitlement } from '../../middleware/entitlementMiddleware.js';
import { USER_ROLES } from '../../models/User.js';

const router = express.Router();

// Public invitation verification & acceptance
router.get('/invitations/verify', verifyInvite);
router.post('/invitations/accept', authRateLimit, acceptInvite);

// Admin-only invitation management
router.use('/invitations', protect, authorizeRoles(USER_ROLES.ADMIN));
router.post('/invitations', requireEntitlement('users'), inviteUser);
router.get('/invitations', getInvitations);
router.post('/invitations/:id/resend', resendInvite);
router.delete('/invitations/:id', revokeInvite);

export default router;
