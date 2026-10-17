/* eslint-disable react-refresh/only-export-components */
import React, { createContext, useEffect, useState, useContext } from 'react';
import api from '../services/api';

const AuthContext = createContext();
export const useAuth = () => useContext(AuthContext);

const readStoredUser = () => {
  try {
    const storedUser = localStorage.getItem('user');
    return storedUser ? JSON.parse(storedUser) : null;
  } catch {
    return null;
  }
};

export const AuthProvider = ({ children }) => {
  const [user, setUser] = useState(readStoredUser);
  const [initializing, setInitializing] = useState(true);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);

  const clearSession = () => {
    localStorage.removeItem('user');
    setUser(null);
  };

  const refreshUser = async () => {
    const response = await api.get('/auth/profile');
    localStorage.setItem('user', JSON.stringify(response.data));
    setUser(response.data);
    return response.data;
  };

  useEffect(() => {
    let active = true;
    const validateSession = async () => {
      try {
        const response = await api.get('/auth/profile');
        if (!active) return;
        localStorage.setItem('user', JSON.stringify(response.data));
        setUser(response.data);
      } catch {
        if (active) clearSession();
      } finally {
        if (active) setInitializing(false);
      }
    };
    validateSession();
    return () => { active = false; };
  }, []);

const resolveAuthErrorMessage = (requestError, fallback) => {
  if (requestError.response?.data?.message) {
    return requestError.response.data.message;
  }
  if (requestError.code === 'ECONNABORTED') {
    return 'The finance server took too long to respond.';
  }
  if (requestError.response?.status === 503) {
    return 'The finance service is temporarily unavailable. Please try again shortly.';
  }
  if (requestError.response?.status >= 500) {
    return 'The finance server encountered an internal error. Please try again later.';
  }
  if (!requestError.response) {
    return 'Cannot connect to the finance server. Check the API URL and backend status.';
  }
  return fallback;
};

  const login = async (email, password) => {
    setLoading(true);
    setError(null);
    try {
      const response = await api.post('/auth/login', { email, password });
      const userData = response.data;
      localStorage.setItem('user', JSON.stringify(userData));
      setUser(userData);
      setInitializing(false);
      return { success: true };
    } catch (requestError) {
      const message = resolveAuthErrorMessage(
        requestError,
        'Cannot connect to the finance server. Check the API URL and backend status.'
      );
      setError(message);
      return { success: false, message };
    } finally {
      setLoading(false);
    }
  };

  const googleLogin = async (credential) => {
    setLoading(true);
    setError(null);
    try {
      const response = await api.post('/auth/google', { credential });
      const userData = response.data;
      localStorage.setItem('user', JSON.stringify(userData));
      setUser(userData);
      setInitializing(false);
      return { success: true };
    } catch (requestError) {
      const message = resolveAuthErrorMessage(
        requestError,
        'Google login failed. Please try again.'
      );
      setError(message);
      return { success: false, message };
    } finally {
      setLoading(false);
    }
  };

  const register = async ({ username, email, password, organizationName }) => {
    setLoading(true);
    setError(null);
    try {
      const response = await api.post('/auth/register', { username, email, password, organizationName });
      const userData = response.data;
      localStorage.setItem('user', JSON.stringify(userData));
      setUser(userData);
      setInitializing(false);
      return { success: true };
    } catch (requestError) {
      const message = resolveAuthErrorMessage(
        requestError,
        'Registration failed. Check the details and try again.'
      );
      setError(message);
      return { success: false, message };
    } finally {
      setLoading(false);
    }
  };

  const logout = async () => {
    try { await api.post('/auth/logout'); } catch { /* Local sign-out must still complete. */ }
    clearSession();
  };

  const updateProfile = async (profileData) => {
    setLoading(true);
    setError(null);
    try {
      const response = await api.put('/auth/profile', {
        username: profileData.username,
        email: profileData.email,
        phone: profileData.phone,
      });
      localStorage.setItem('user', JSON.stringify(response.data));
      setUser(response.data);
      return { success: true, user: response.data };
    } catch (requestError) {
      const message = requestError.response?.data?.message || 'Profile update failed';
      setError(message);
      return { success: false, message };
    } finally {
      setLoading(false);
    }
  };

  return <AuthContext.Provider value={{ user, initializing, loading, error, login, googleLogin, register, logout, updateProfile, refreshUser }}>{children}</AuthContext.Provider>;
};
