export const CONTRACT_STATUSES = Object.freeze(['Draft', 'Under Review', 'Ready to Send', 'Sent to Client', 'Pending Signature', 'Active', 'Cancelled', 'Terminated', 'Approved', 'Sent', 'Accepted', 'Completed']);
export const CONTRACT_LIFECYCLE = Object.freeze(['Draft', 'Under Review', 'Ready to Send', 'Sent to Client', 'Pending Signature', 'Active']);
export const CONTRACT_CURRENCIES = Object.freeze(['INR', 'USD']);
export const CONTRACT_DOCUMENT_TYPES = Object.freeze(['Generated Contract', 'Signed Contract', 'Proposal', 'Statement of Work', 'Purchase Order', 'Amendment', 'NDA', 'Agreement', 'Other']);
export const CONTRACT_TYPES = Object.freeze(['Service Agreement', 'Software Development Contract', 'Maintenance / AMC Contract', 'Consulting Agreement', 'Statement of Work (SOW)', 'Retainer Agreement', 'NDA', 'Other']);

const dateOnly = /^\d{4}-\d{2}-\d{2}$/;
const optionalText = (value, max) => value === undefined ? undefined : String(value || '').trim().slice(0, max) || null;
const optionalMoney = (value, field) => {
  if (value === undefined || value === null || value === '') return null;
  const amount = Number(value);
  if (!Number.isFinite(amount) || amount < 0) throw Object.assign(new Error(`${field} must be a non-negative number.`), { statusCode: 400 });
  return amount;
};
const optionalDate = (value, field) => {
  if (value === undefined) return undefined;
  if (value === null || value === '') return null;
  if (!dateOnly.test(String(value)) || Number.isNaN(new Date(`${value}T00:00:00Z`).getTime())) throw Object.assign(new Error(`${field} must use YYYY-MM-DD.`), { statusCode: 400 });
  return String(value);
};

export const validateContractInput = (input, existing = null) => {
  const title = input.title !== undefined ? optionalText(input.title, 255) : existing?.title ?? null;
  const contractNumber = input.contractNumber !== undefined ? optionalText(input.contractNumber, 255) : existing?.contractNumber ?? null;
  if (!title && !contractNumber) throw Object.assign(new Error('Contract title or contract number is required.'), { statusCode: 400 });
  const status = input.status || existing?.status || 'Draft';
  if (!CONTRACT_STATUSES.includes(status)) throw Object.assign(new Error(`Status must be one of: ${CONTRACT_STATUSES.join(', ')}.`), { statusCode: 400 });
  const currency = String(input.currency || existing?.currency || 'INR').toUpperCase();
  if (!CONTRACT_CURRENCIES.includes(currency)) throw Object.assign(new Error(`Currency must be one of: ${CONTRACT_CURRENCIES.join(', ')}.`), { statusCode: 400 });
  const valueInput = input.contractValue !== undefined ? input.contractValue : existing?.contractValue;
  const contractValue = optionalMoney(valueInput, 'Contract value');
  const baseValue = input.baseValue !== undefined ? optionalMoney(input.baseValue, 'Base value') : existing?.baseValue ?? contractValue;
  const taxAmount = input.taxAmount !== undefined ? optionalMoney(input.taxAmount, 'Tax amount') : existing?.taxAmount ?? 0;
  const totalValue = input.totalValue !== undefined ? optionalMoney(input.totalValue, 'Total value') : existing?.totalValue ?? (baseValue !== null ? Number(baseValue) + Number(taxAmount || 0) : contractValue);
  const effectiveDate = optionalDate(input.effectiveDate !== undefined ? input.effectiveDate : existing?.effectiveDate, 'Effective date');
  const contractDate = optionalDate(input.contractDate !== undefined ? input.contractDate : existing?.contractDate, 'Contract date') || effectiveDate || new Date().toISOString().slice(0, 10);
  const startDate = optionalDate(input.startDate !== undefined ? input.startDate : existing?.startDate, 'Start date');
  const endDate = optionalDate(input.endDate !== undefined ? input.endDate : existing?.endDate, 'End date');
  const signedDate = optionalDate(input.signedDate !== undefined ? input.signedDate : existing?.signedDate, 'Signed date');
  if (startDate && endDate && endDate < startDate) throw Object.assign(new Error('End date must be on or after start date.'), { statusCode: 400 });
  const contractType = input.contractType !== undefined ? optionalText(input.contractType, 255) : existing?.contractType ?? null;
  if (!contractType) throw Object.assign(new Error('Contract type is required.'), { statusCode: 400 });
  if (!CONTRACT_TYPES.includes(contractType)) throw Object.assign(new Error(`Contract type must be one of: ${CONTRACT_TYPES.join(', ')}.`), { statusCode: 400 });
  const requestedCustomType = input.customContractType !== undefined ? optionalText(input.customContractType, 255) : existing?.customContractType ?? null;
  if (contractType === 'Other' && !requestedCustomType) throw Object.assign(new Error('Specify Contract Type is required when Contract Type is Other.'), { statusCode: 400 });
  const customContractType = contractType === 'Other' ? requestedCustomType : null;
  return {
    contractNumber, title, status, currency, contractValue: contractValue ?? totalValue, baseValue, taxAmount, totalValue, contractDate, effectiveDate, startDate, endDate, signedDate,
    description: input.description !== undefined ? optionalText(input.description, 10000) : existing?.description ?? null,
    workType: input.workType !== undefined ? optionalText(input.workType, 255) || 'Client Project' : existing?.workType ?? 'Client Project',
    contractType, customContractType,
    paymentTerms: input.paymentTerms !== undefined ? optionalText(input.paymentTerms, 10000) : existing?.paymentTerms ?? null,
    notes: input.notes !== undefined ? optionalText(input.notes, 10000) : existing?.notes ?? null,
  };
};

export const validateContractDocumentMetadata = ({ documentType, description }) => {
  const normalizedType = String(documentType || '').trim();
  if (!CONTRACT_DOCUMENT_TYPES.includes(normalizedType)) throw Object.assign(new Error(`Document type must be one of: ${CONTRACT_DOCUMENT_TYPES.join(', ')}.`), { statusCode: 400 });
  return { documentType: normalizedType, description: optionalText(description, 2000) };
};

export const derivedContractStatus = (contract, today = new Date().toISOString().slice(0, 10)) => contract.status === 'Active' && contract.endDate && String(contract.endDate) < today ? 'Expired' : contract.status;
export const getContractTypeDisplay = (contract) => contract?.contractType === 'Other' && String(contract?.customContractType || '').trim() ? String(contract.customContractType).trim() : contract?.contractType || 'Not set';
