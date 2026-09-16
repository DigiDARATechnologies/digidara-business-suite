import api from '../../../services/api';

export const getContracts = async (params = {}) => (await api.get('/contracts', { params })).data.contracts;
export const createClientContract = async (payload) => (await api.post('/contracts', payload)).data.contract;
export const getNextContractNumber = async () => (await api.get('/contracts/next-number')).data.contractNumber;
export const getProjectContracts = async (projectId) => (await api.get(`/projects/${projectId}/contracts`)).data.contracts;
export const createContract = async (projectId, payload) => (await api.post(`/projects/${projectId}/contracts`, payload)).data.contract;
export const getContract = async (id) => (await api.get(`/contracts/${id}`, {
  // Contract workflow actions change state immediately; never reuse a cached
  // detail response after review, send, signed upload, or activation.
  params: { _: Date.now() },
})).data.contract;
export const updateContract = async (id, payload) => (await api.put(`/contracts/${id}`, payload)).data.contract;
export const deleteContract = async (id, reason) => (await api.delete(`/contracts/${id}`, { data: { reason } })).data;
export const transitionContract = async (id, payload) => (await api.post(`/contracts/${id}/transition`, payload)).data.contract;
export const generateContractPdf = async (id) => (await api.post(`/contracts/${id}/generate-pdf`)).data.document;
export const sendContractToClient = async (id, contractDocumentId) => (await api.post(`/contracts/${id}/send`, { contractDocumentId })).data;
export const activateContract = async (id) => (await api.post(`/contracts/${id}/activate`)).data.contract;
export const getContractTemplates = async () => (await api.get('/contracts/templates/list')).data.templates;
export const uploadContractDocument = async (contractId, { file, documentType, description }) => (await api.post(`/contracts/${contractId}/documents`, file, {
  params: { documentType, description },
  headers: { 'Content-Type': file.type || 'application/octet-stream', 'X-File-Name': encodeURIComponent(file.name) },
  timeout: 30000,
})).data.document;
export const openContractDocument = async (id) => {
  const response = await api.get(`/contract-documents/${id}/file`, { responseType: 'blob', timeout: 30000 });
  const url = URL.createObjectURL(response.data);
  const anchor = document.createElement('a');
  anchor.href = url; anchor.target = '_blank'; anchor.rel = 'noopener noreferrer'; anchor.click();
  setTimeout(() => URL.revokeObjectURL(url), 60000);
};
