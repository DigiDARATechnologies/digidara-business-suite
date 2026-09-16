import express from 'express';
import {
  createProject,
  getProjects,
  getProjectById,
  updateProject,
  deleteProject
} from '../../controllers/projects/projectController.js';
import { authorizeRoles, protect } from '../../middleware/authMiddleware.js';
import { requireEntitlement } from '../../middleware/entitlementMiddleware.js';
import { USER_ROLES } from '../../models/User.js';
import { createProjectContract, listProjectContracts } from '../../controllers/contracts/contractController.js';

const router = express.Router();

// Apply 'protect' middleware to all project routes
router.use(protect);

router.post('/', requireEntitlement('projects'), createProject);
router.get('/', getProjects);
router.get('/:projectId/contracts', listProjectContracts);
router.post('/:projectId/contracts', requireEntitlement('contracts'), createProjectContract);
router.get('/:id', getProjectById);
router.put('/:id', updateProject);
router.delete('/:id', authorizeRoles(USER_ROLES.ADMIN), deleteProject);

export default router;
