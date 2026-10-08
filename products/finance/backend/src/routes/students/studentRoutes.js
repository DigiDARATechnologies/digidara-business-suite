import express from 'express';
import {
  createStudent,
  getStudents,
  getStudentById,
  updateStudent,
  deleteStudent
} from '../../controllers/students/studentController.js';
import { authorizeRoles, protect } from '../../middleware/authMiddleware.js';
import { requireEntitlement } from '../../middleware/entitlementMiddleware.js';
import { requireStudentsModule } from '../../middleware/moduleMiddleware.js';
import { USER_ROLES } from '../../models/User.js';

const router = express.Router();

// Apply 'protect' middleware to all student routes
router.use(protect);
router.use(requireStudentsModule);

router.post('/', requireEntitlement('students'), createStudent);
router.get('/', getStudents);
router.get('/:id', getStudentById);
router.put('/:id', updateStudent);
router.delete('/:id', authorizeRoles(USER_ROLES.ADMIN), deleteStudent);

export default router;
