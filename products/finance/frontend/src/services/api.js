import axios from 'axios';

const apiBaseUrl = import.meta.env.VITE_API_BASE_URL;

if (!apiBaseUrl) {
  throw new Error('VITE_API_BASE_URL is not configured.');
}

// Create an Axios instance with a base URL pointing to our backend API
const api = axios.create({
  baseURL: apiBaseUrl,
  timeout: 8000,
  withCredentials: true,
});
let redirectingToLogin = false;

// --- Request Interceptor ---
api.interceptors.request.use(
  (config) => config,
  (error) => {
    return Promise.reject(error);
  }
);

// --- Response Interceptor ---
// Runs after every response received from the backend.
// If a 401 (Unauthorized) is received, clear auth data and redirect to login.
api.interceptors.response.use(
  (response) => response,
  (error) => {
    if (error.response?.status === 401) {
      // Token is missing or expired — clear storage and force re-login
      localStorage.removeItem('user');
      // Only redirect if not already on the login page
      if (window.location.pathname !== '/login' && !redirectingToLogin) {
        redirectingToLogin = true;
        window.location.replace('/login');
      }
    }
    return Promise.reject(error);
  }
);

export default api;
