import React from 'react';
import Logo from './Logo';

export default function Loader({ fullScreen = false, text = "Loading..." }) {
  const content = (
    <div className="flex flex-col justify-center items-center p-8 space-y-6">
      
      {/* Animated Rings & Logo */}
      <div className="relative flex justify-center items-center w-24 h-24">
        {/* Outer slow ring */}
        <div className="absolute inset-0 rounded-full border-2 border-[var(--border)] animate-[spin_3s_linear_infinite]"></div>
        
        {/* Inner fast gradient ring */}
        <div className="absolute inset-2 rounded-full border-t-2 border-r-2 border-transparent border-t-[var(--purple-500)] border-r-[var(--accent-600)] animate-spin"></div>
        
        {/* Center Logo */}
        <div className="bg-white rounded-full p-2 shadow-sm relative z-10">
          <Logo size="h-8" />
        </div>
      </div>

      {/* Loading Text */}
      {text && (
        <div className="flex items-center gap-2">
          <p className="text-slate-500 font-medium tracking-wide animate-pulse">{text}</p>
        </div>
      )}
    </div>
  );

  if (fullScreen) {
    return (
      <div className="fixed inset-0 z-50 bg-[var(--purple-50)]/90 backdrop-blur-sm flex items-center justify-center">
        {content}
      </div>
    );
  }

  return (
    <div className="w-full h-full min-h-[300px] flex items-center justify-center">
      {content}
    </div>
  );
}
