import express from 'express';
import { changePassword, getProfile, listSessions, logoutUser, registerUser, loginUser, googleAuth, revokeOtherSessions, updateProfile } from '../../controllers/auth/authController.js';
import { protect } from '../../middleware/authMiddleware.js';
import { authRateLimit } from '../../middleware/rateLimit.js';

const router = express.Router();

// @route   POST /api/auth/register
// @desc    Register a new user
router.post('/register', authRateLimit, registerUser);

// @route   POST /api/auth/login
// @desc    Login a user
router.post('/login', authRateLimit, loginUser);

// @route   POST /api/auth/google
// @desc    Continue with Google
router.post('/google', authRateLimit, googleAuth);

router.get('/profile', protect, getProfile);

// @route   PUT /api/auth/profile
// @desc    Update logged-in user profile
router.put('/profile', protect, updateProfile);
router.post('/logout', protect, logoutUser);
router.get('/sessions', protect, listSessions);
router.post('/sessions/revoke-others', protect, revokeOtherSessions);
router.post('/change-password', protect, authRateLimit, changePassword);

export default router;
