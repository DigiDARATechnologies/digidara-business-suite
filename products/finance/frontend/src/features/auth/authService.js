import api from '../../services/api';

// Register a new user
export const registerUser = async (userData) => {
  const response = await api.post('/auth/register', userData);
  return response.data;
};

// Login a user
export const loginUser = async (credentials) => {
  const response = await api.post('/auth/login', credentials);
  return response.data;
};

// Logout a user
export const logoutUser = () => {
  localStorage.removeItem('token');
};
