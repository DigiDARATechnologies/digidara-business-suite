/* eslint-disable react-refresh/only-export-components */
import React, { createContext, useContext, useEffect, useMemo, useState } from 'react';

const STORAGE_KEY = 'digidara-theme';

const accentPalettes = {
  purple: {
    '--purple-950': '#120A2A',
    '--purple-900': '#1A103D',
    '--purple-800': '#24144F',
    '--purple-700': '#301766',
    '--purple-600': '#7C3AED',
    '--purple-500': '#9333EA',
    '--purple-400': '#A890FF',
    '--purple-100': '#EDE8FF',
    '--purple-50': '#F3EFFF',
    '--accent-700': '#5640D4',
    '--accent-600': '#6F4EF6',
    '--accent-500': '#A890FF',
    '--accent-100': '#EDE8FF',
  },
  'soft-purple': {
    '--purple-950': '#2E1065',
    '--purple-900': '#4C1D95',
    '--purple-800': '#5B21B6',
    '--purple-700': '#6D28D9',
    '--purple-600': '#8B5CF6',
    '--purple-500': '#A78BFA',
    '--purple-400': '#C4B5FD',
    '--purple-100': '#F1ECFF',
    '--purple-50': '#F8F5FF',
    '--accent-700': '#6D28D9',
    '--accent-600': '#8B5CF6',
    '--accent-500': '#C4B5FD',
    '--accent-100': '#F1ECFF',
  },
  'dark-purple': {
    '--purple-950': '#0B061A',
    '--purple-900': '#160B35',
    '--purple-800': '#24104F',
    '--purple-700': '#35156D',
    '--purple-600': '#5B21B6',
    '--purple-500': '#7C3AED',
    '--purple-400': '#A78BFA',
    '--purple-100': '#E9D5FF',
    '--purple-50': '#F5F0FF',
    '--accent-700': '#4C1D95',
    '--accent-600': '#6D28D9',
    '--accent-500': '#A78BFA',
    '--accent-100': '#E9D5FF',
  },
  amber: {
    '--purple-950': '#2A1605',
    '--purple-900': '#451A03',
    '--purple-800': '#78350F',
    '--purple-700': '#B45309',
    '--purple-600': '#D97706',
    '--purple-500': '#F59E0B',
    '--purple-400': '#FBBF24',
    '--purple-100': '#FEF3C7',
    '--purple-50': '#FFFBEB',
    '--accent-700': '#B45309',
    '--accent-600': '#D97706',
    '--accent-500': '#F59E0B',
    '--accent-100': '#FEF3C7',
  },
  cyan: {
    '--purple-950': '#082F49',
    '--purple-900': '#164E63',
    '--purple-800': '#155E75',
    '--purple-700': '#0E7490',
    '--purple-600': '#0891B2',
    '--purple-500': '#06B6D4',
    '--purple-400': '#67E8F9',
    '--purple-100': '#CFFAFE',
    '--purple-50': '#ECFEFF',
    '--accent-700': '#0E7490',
    '--accent-600': '#0891B2',
    '--accent-500': '#06B6D4',
    '--accent-100': '#CFFAFE',
  },
};

const defaultTheme = {
  mode: 'light',
  accent: 'purple',
};

const ThemeContext = createContext();

const readStoredTheme = () => {
  try {
    const stored = localStorage.getItem(STORAGE_KEY);
    return stored ? { ...defaultTheme, ...JSON.parse(stored) } : defaultTheme;
  } catch {
    return defaultTheme;
  }
};

export const ThemeProvider = ({ children }) => {
  const [theme, setTheme] = useState(readStoredTheme);

  useEffect(() => {
    const root = document.documentElement;
    const palette = accentPalettes[theme.accent] || accentPalettes.purple;

    root.dataset.theme = theme.mode;
    root.dataset.accent = theme.accent;
    root.classList.toggle('dark', theme.mode === 'dark');
    Object.entries(palette).forEach(([key, value]) => {
      root.style.setProperty(key, value);
    });
    localStorage.setItem(STORAGE_KEY, JSON.stringify(theme));
  }, [theme]);

  const value = useMemo(() => ({
    theme,
    accentPalettes,
    applyTheme: setTheme,
  }), [theme]);

  return <ThemeContext.Provider value={value}>{children}</ThemeContext.Provider>;
};

export const useTheme = () => useContext(ThemeContext);
