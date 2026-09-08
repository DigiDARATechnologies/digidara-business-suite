import express from 'express';
import { authorizeRoles, protect } from '../../middleware/authMiddleware.js';
import { USER_ROLES } from '../../models/User.js';
import { createClientPayment, createInvoicePayment, createStudentPayment, listClientPayments, listInvoicePayments, listStudentPaymentActivity, listStudentPayments, reverseRecordedPayment } from '../../controllers/payments/paymentController.js';

const router = express.Router();
router.use(protect);
router.get('/student-activity', listStudentPaymentActivity);
router.post('/invoice/:invoiceId', createInvoicePayment);
router.get('/invoice/:invoiceId', listInvoicePayments);
router.post('/student/:studentId', createStudentPayment);
router.get('/student/:studentId', listStudentPayments);
router.post('/client/:clientId', createClientPayment);
router.get('/client/:clientId', listClientPayments);
router.post('/:id/reverse', authorizeRoles(USER_ROLES.ADMIN), reverseRecordedPayment);
export default router;
