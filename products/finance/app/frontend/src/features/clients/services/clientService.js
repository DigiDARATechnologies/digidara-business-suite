import api from '../../../services/api';

// Fetch all clients
export const getClients = async () => {
  const response = await api.get('/clients');
  return response.data;
};

// Create a new client
export const createClient = async (clientData) => {
  const response = await api.post('/clients', clientData);
  return response.data;
};

// Update an existing client
export const updateClient = async (id, clientData) => {
  const response = await api.put(`/clients/${id}`, clientData);
  return response.data;
};

// Delete a client
export const deleteClient = async (id, reason) => {
  const response = await api.delete(`/clients/${id}`, { data: { reason } });
  return response.data;
};
