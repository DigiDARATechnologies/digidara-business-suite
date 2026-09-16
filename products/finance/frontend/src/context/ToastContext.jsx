/* eslint-disable react-refresh/only-export-components */
import React, { createContext, useContext, useState, useCallback } from 'react';
import { FiCheckCircle, FiAlertCircle, FiInfo, FiX, FiAlertTriangle } from 'react-icons/fi';

const ToastContext = createContext(null);

export function ToastProvider({ children }) {
  const [toasts, setToasts] = useState([]);

  const removeToast = useCallback((id) => {
    setToasts((prev) =>
      prev.map((t) => (t.id === id ? { ...t, isClosing: true } : t))
    );
    // Remove from DOM after animation completes
    setTimeout(() => {
      setToasts((prev) => prev.filter((t) => t.id !== id));
    }, 300);
  }, []);

  const addToast = useCallback((message, type = 'info', duration = 4000) => {
    const id = Date.now().toString() + Math.random().toString(36).substr(2, 9);
    setToasts((prev) => [...prev, { id, message, type }]);

    if (duration > 0) {
      setTimeout(() => {
        removeToast(id);
      }, duration);
    }
  }, [removeToast]);

  return (
    <ToastContext.Provider value={{ addToast }}>
      {children}
      <div className="fixed top-6 left-1/2 -translate-x-1/2 z-[9999] flex flex-col items-center gap-2.5 pointer-events-none w-full max-w-lg px-4">
        {toasts.map((toast) => (
          <ToastItem 
            key={toast.id} 
            toast={toast} 
            onClose={() => removeToast(toast.id)} 
          />
        ))}
      </div>
    </ToastContext.Provider>
  );
}

export const useToast = () => {
  const context = useContext(ToastContext);
  if (!context) {
    throw new Error('useToast must be used within a ToastProvider');
  }
  return context;
};

// Internal Toast Item Component
function ToastItem({ toast, onClose }) {
  const config = {
    success: { 
      icon: FiCheckCircle, 
      colors: 'bg-emerald-50/95 text-emerald-950 border-emerald-200 shadow-emerald-500/10 dark:bg-emerald-950/90 dark:text-emerald-100 dark:border-emerald-800', 
      iconColor: 'text-emerald-600 dark:text-emerald-400' 
    },
    error: { 
      icon: FiAlertCircle, 
      colors: 'bg-rose-50/95 text-rose-950 border-rose-200 shadow-rose-500/10 dark:bg-rose-950/90 dark:text-rose-100 dark:border-rose-800', 
      iconColor: 'text-rose-600 dark:text-rose-400' 
    },
    warning: { 
      icon: FiAlertTriangle, 
      colors: 'bg-amber-50/95 text-amber-950 border-amber-200 shadow-amber-500/10 dark:bg-amber-950/90 dark:text-amber-100 dark:border-amber-800', 
      iconColor: 'text-amber-600 dark:text-amber-400' 
    },
    info: { 
      icon: FiInfo, 
      colors: 'bg-purple-50/95 text-purple-950 border-purple-200 shadow-purple-500/10 dark:bg-purple-950/90 dark:text-purple-100 dark:border-purple-800', 
      iconColor: 'text-purple-600 dark:text-purple-400' 
    },
  };

  const { icon: Icon, colors, iconColor } = config[toast.type] || config.info;

  return (
    <div
      className={`pointer-events-auto flex items-center gap-3 w-full sm:w-[420px] px-4 py-3.5 rounded-2xl border shadow-xl backdrop-blur-xl transition-all duration-300 ${colors} ${toast.isClosing ? 'animate-toast-out' : 'animate-toast-in'}`}
      role="alert"
    >
      <Icon className={`shrink-0 w-5 h-5 ${iconColor}`} />
      <div className="flex-1 min-w-0">
        <p className="text-sm font-semibold leading-snug">{toast.message}</p>
      </div>
      <button
        onClick={onClose}
        className="shrink-0 p-1.5 rounded-xl transition-colors hover:bg-black/10 dark:hover:bg-white/10"
        aria-label="Close"
      >
        <FiX className="w-4 h-4 opacity-70 hover:opacity-100" />
      </button>
    </div>
  );
}
