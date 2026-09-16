import express from 'express';
import { getCompanyProfile, updateCompanyProfile } from '../../controllers/settings/settingsController.js';
import { authorizeRoles, protect } from '../../middleware/authMiddleware.js';
import { USER_ROLES } from '../../models/User.js';
import { getReminderSettings, updateReminderSettings } from '../../controllers/settings/reminderSettingsController.js';

const router = express.Router();

router.use(protect);

router.get('/company-profile', getCompanyProfile);
router.put('/company-profile', authorizeRoles(USER_ROLES.ADMIN), updateCompanyProfile);
router.get('/reminder-configuration', getReminderSettings);
router.put('/reminder-configuration', authorizeRoles(USER_ROLES.ADMIN), updateReminderSettings);

export default router;
