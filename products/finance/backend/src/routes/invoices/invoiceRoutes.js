import express from 'express';
import {
  createInvoice,
  getInvoices,
  getNextInvoiceNumberPreview,
  getInvoiceById,
  updateInvoice,
  deleteInvoice
} from '../../controllers/invoices/invoiceController.js';
import { authorizeRoles, protect } from '../../middleware/authMiddleware.js';
import { requireEntitlement } from '../../middleware/entitlementMiddleware.js';
import { USER_ROLES } from '../../models/User.js';

const router = express.Router();

// Apply 'protect' middleware to all invoice routes
router.use(protect);

router.post('/', requireEntitlement('invoices'), createInvoice);
router.get('/', getInvoices);
router.get('/next-number', getNextInvoiceNumberPreview);
router.get('/:id', getInvoiceById);
router.put('/:id', updateInvoice);
router.delete('/:id', authorizeRoles(USER_ROLES.ADMIN), deleteInvoice);

export default router;
