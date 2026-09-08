export const CONTRACT_TYPES = ['Service Agreement', 'Software Development Contract', 'Maintenance / AMC Contract', 'Consulting Agreement', 'Statement of Work (SOW)', 'Retainer Agreement', 'NDA', 'Other'];
export const getContractTypeDisplay = (contract) => contract?.contractType === 'Other' && String(contract?.customContractType || '').trim() ? String(contract.customContractType).trim() : contract?.contractType || 'Not set';
export const contractTypeFormValues = (contract) => {
  const stored = String(contract?.contractType || '').trim();
  if (!stored) return { contractType: '', customContractType: '' };
  if (CONTRACT_TYPES.includes(stored)) return { contractType: stored, customContractType: stored === 'Other' ? String(contract?.customContractType || '') : '' };
  return { contractType: 'Other', customContractType: stored };
};
