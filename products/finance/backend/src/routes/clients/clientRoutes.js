import express from 'express';
import {
  createClient,
  getClients,
  getClientById,
  updateClient,
  deleteClient
} from '../../controllers/clients/clientController.js';
import { createClientContract, listContracts } from '../../controllers/contracts/contractController.js';
import { authorizeRoles, protect } from '../../middleware/authMiddleware.js';
import { requireEntitlement } from '../../middleware/entitlementMiddleware.js';
import { USER_ROLES } from '../../models/User.js';

const router = express.Router();

// Apply 'protect' middleware to all client routes
router.use(protect);

router.post('/', requireEntitlement('clients'), createClient);
router.get('/', getClients);
router.get('/:clientId/contracts', listContracts);
router.post('/:clientId/contracts', requireEntitlement('contracts'), createClientContract);
router.get('/:id', getClientById);
router.put('/:id', updateClient);
router.delete('/:id', authorizeRoles(USER_ROLES.ADMIN), deleteClient);

export default router;
