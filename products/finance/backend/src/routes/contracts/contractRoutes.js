import express from 'express';
import { authorizeRoles, protect } from '../../middleware/authMiddleware.js';
import { requireEntitlement } from '../../middleware/entitlementMiddleware.js';
import { USER_ROLES } from '../../models/User.js';
import { activateContract, createClientContract, createContractTemplate, deleteContract, generateContractPdf, getContractById, getContractDocumentFile, getNextContractNumberPreview, listContractDocuments, listContracts, listContractTemplates, sendContractToClient, transitionContract, updateContract, uploadContractDocument } from '../../controllers/contracts/contractController.js';
import { maxContractUploadBytes } from '../../services/contracts/contractDocumentStorageService.js';

export const contractRouter = express.Router();
contractRouter.use(protect);
contractRouter.get('/', listContracts);
contractRouter.post('/', requireEntitlement('contracts'), createClientContract);
contractRouter.get('/next-number', getNextContractNumberPreview);
contractRouter.get('/templates/list', listContractTemplates);
contractRouter.post('/templates', authorizeRoles(USER_ROLES.ADMIN), createContractTemplate);
contractRouter.get('/:id', getContractById);
contractRouter.put('/:id', updateContract);
contractRouter.delete('/:id', authorizeRoles(USER_ROLES.ADMIN), deleteContract);
contractRouter.post('/:id/transition', transitionContract);
contractRouter.post('/:id/generate-pdf', generateContractPdf);
contractRouter.post('/:id/send', sendContractToClient);
contractRouter.post('/:id/activate', activateContract);
contractRouter.get('/:id/documents', listContractDocuments);
contractRouter.post('/:id/documents', express.raw({ type: ['image/jpeg', 'image/png', 'application/pdf', 'application/octet-stream'], limit: maxContractUploadBytes() }), uploadContractDocument);

export const contractDocumentRouter = express.Router();
contractDocumentRouter.use(protect);
contractDocumentRouter.get('/:id/file', getContractDocumentFile);
