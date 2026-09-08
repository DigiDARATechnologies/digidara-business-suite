import api from '../../../services/api';

// Fetch all invoices
export const getInvoices = async () => {
  const response = await api.get('/invoices');
  return response.data;
};

export const getInvoiceById = async (id) => (await api.get(`/invoices/${id}`)).data;

// Create a new invoice
export const createInvoice = async (invoiceData) => {
  const response = await api.post('/invoices', invoiceData);
  return response.data;
};

// Preview the next generated invoice number for a category/date
export const getNextInvoiceNumber = async ({ category, issueDate }) => {
  const response = await api.get('/invoices/next-number', {
    params: { category, issueDate },
  });
  return response.data;
};

// Update an existing invoice
export const updateInvoice = async (id, invoiceData) => {
  const response = await api.put(`/invoices/${id}`, invoiceData);
  return response.data;
};

// Delete an invoice
export const deleteInvoice = async (id, reason) => {
  const response = await api.delete(`/invoices/${id}`, { data: { reason } });
  return response.data;
};
