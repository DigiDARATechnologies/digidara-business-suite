import React, { useEffect, useState } from "react";
import { FiCheck, FiMoon, FiSun } from "react-icons/fi";
import { useTheme } from "../../../context/ThemeContext";

const accentColors = [
  { label: "Royal purple", value: "purple", ring: "ring-[var(--purple-600)]", bg: "bg-[var(--purple-600)]" },
  { label: "Soft purple", value: "soft-purple", ring: "ring-[var(--purple-400)]", bg: "bg-[var(--purple-400)]" },
  { label: "Dark purple", value: "dark-purple", ring: "ring-[var(--purple-700)]", bg: "bg-[var(--purple-700)]" },
  { label: "Amber", value: "amber", ring: "ring-[#F59E0B]", bg: "bg-[#F59E0B]" },
  { label: "Cyan", value: "cyan", ring: "ring-cyan-500", bg: "bg-cyan-500" },
];

function ThemeSettings() {
  const { theme, applyTheme } = useTheme();
  const [mode, setMode] = useState(theme.mode);
  const [accent, setAccent] = useState(theme.accent);
  const [message, setMessage] = useState("");

  useEffect(() => {
    setMode(theme.mode);
    setAccent(theme.accent);
  }, [theme]);

  const handleApply = () => {
    applyTheme({ mode, accent });
    setMessage("Theme updated successfully.");
  };

  const handleModeChange = (value) => {
    setMode(value);
    setMessage("");
  };

  const handleAccentChange = (value) => {
    setAccent(value);
    setMessage("");
  };

  return (
    <div className="max-w-2xl space-y-8 pb-8 animate-fade-in">
      <div className="rounded-[20px] border border-[var(--border)] bg-white p-6 shadow-[0_14px_38px_-34px_rgba(36,21,72,0.2)]">
        <h1 className="mb-2 text-3xl font-black tracking-tight text-slate-950">Theme Settings</h1>
        <p className="font-medium text-slate-500">Choose a color mode and accent that suits your finance workspace.</p>
      </div>

      <div className="space-y-6 rounded-[20px] border border-[var(--border)] bg-white p-8 shadow-[0_18px_46px_-40px_rgba(36,21,72,0.24)]">
        <p className="text-xs font-bold uppercase tracking-wider text-slate-700">Color Mode</p>

        <div className="grid grid-cols-2 gap-4">
          {[
            { value: "light", Icon: FiSun, label: "Light Mode", sub: "Clean workspace" },
            { value: "dark", Icon: FiMoon, label: "Dark Mode", sub: "Lower brightness" },
          ].map(({ value, Icon, label, sub }) => (
            <button
              key={value}
              type="button"
              onClick={() => handleModeChange(value)}
              className={`theme-mode-preview theme-mode-preview--${value} relative flex flex-col items-center justify-center gap-3 rounded-[20px] border-2 p-6 transition-all duration-200 ${
                mode === value ? "border-[var(--purple-600)] bg-[#ECE6FB] shadow-sm" : "border-[var(--border)] bg-white hover:border-[#BEB3D4] hover:bg-[var(--purple-50)]"
              }`}
            >
              {mode === value && (
                <div className="absolute right-3 top-3 flex h-5 w-5 items-center justify-center rounded-full bg-[var(--purple-600)]">
                  <FiCheck className="text-white" size={11} strokeWidth={3} />
                </div>
              )}
              <Icon size={28} className={`theme-mode-preview__icon ${mode === value ? "text-[var(--purple-600)]" : "text-slate-400"}`} />
              <div className="text-center">
                <span className={`theme-mode-preview__label block text-sm font-black ${mode === value ? "text-[var(--purple-950)]" : "text-slate-700"}`}>{label}</span>
                <span className="theme-mode-preview__description text-xs font-medium text-slate-400">{sub}</span>
              </div>
            </button>
          ))}
        </div>

        <div className="border-t border-[var(--border)] pt-6">
          <p className="mb-5 text-xs font-bold uppercase tracking-wider text-slate-700">Accent Color</p>
          <div className="flex flex-wrap gap-4">
            {accentColors.map((color) => (
              <button
                key={color.value}
                type="button"
                onClick={() => handleAccentChange(color.value)}
                title={color.label}
                className={`relative h-10 w-10 rounded-full ${color.bg} transition-all duration-200 ${
                  accent === color.value ? `scale-110 ring-2 ring-offset-2 ${color.ring}` : "opacity-70 hover:scale-105 hover:opacity-100"
                }`}
              >
                {accent === color.value && <FiCheck className="absolute inset-0 m-auto text-white" size={14} strokeWidth={3} />}
              </button>
            ))}
          </div>
          <p className="mt-3 text-xs font-medium text-slate-400">Selected: <span className="theme-selected-accent font-bold capitalize text-slate-600">{accent}</span></p>
        </div>

        {message && (
          <div className="rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm font-bold text-emerald-700">
            {message}
          </div>
        )}

        <div className="flex justify-end pt-2">
          <button type="button" onClick={handleApply} className="rounded-xl bg-[#674BD8] px-6 py-2.5 font-bold text-white shadow-sm transition-colors hover:bg-[#5A3FC8]">
            Apply Theme
          </button>
        </div>
      </div>
    </div>
  );
}

export default ThemeSettings;
