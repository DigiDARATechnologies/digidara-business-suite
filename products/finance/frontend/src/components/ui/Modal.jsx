import React, { useEffect } from 'react';
import { FiX } from 'react-icons/fi';

function Modal({ isOpen, onClose, title, children, modalClassName = '' }) {
  // Prevent body scrolling when modal is open
  useEffect(() => {
    if (isOpen) {
      document.body.style.overflow = 'hidden';
    } else {
      document.body.style.overflow = 'unset';
    }
    return () => {
      document.body.style.overflow = 'unset';
    };
  }, [isOpen]);

  if (!isOpen) return null;

  return (
    <div className="fixed inset-0 z-[100] flex items-center justify-center p-4 sm:p-6 animate-fade-in">
      {/* Backdrop */}
      <div 
        className="absolute inset-0 bg-[#1E1C25]/45 backdrop-blur-sm"
        onClick={onClose}
        aria-hidden="true"
      ></div>

      {/* Modal Card */}
      <div 
        className={`relative my-auto flex max-h-[90vh] w-full max-w-2xl flex-col overflow-hidden rounded-2xl border border-[#DDD7E8] bg-white shadow-[0_24px_70px_rgba(30,28,37,0.2)] animate-slide-up ${modalClassName}`}
        role="dialog"
        aria-modal="true"
        aria-labelledby="modal-title"
      >
        {/* Header */}
        <div className="flex items-center justify-between border-b border-[#DDD7E8] bg-[#FAF9FC] px-6 py-4">
          <h2 id="modal-title" className="text-lg font-bold text-[#1E1C25]">{title}</h2>
          <button 
            onClick={onClose}
            className="-mr-2 rounded-xl p-2 text-[#898390] transition-colors hover:bg-[#ECE6FB] hover:text-[#4A367A] focus:outline-none focus:ring-2 focus:ring-[#7254DA]/25"
            aria-label="Close modal"
          >
            <FiX size={20} />
          </button>
        </div>

        {/* Body (scrollable) */}
        <div className="p-6 overflow-y-auto">
          {children}
        </div>
      </div>
    </div>
  );
}

export default Modal;
