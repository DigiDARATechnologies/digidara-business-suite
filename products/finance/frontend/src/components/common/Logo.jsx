import React from 'react';
import logo from '../../assets/logos/DD logo.jpg';

export default function Logo({ size = 'h-10', className = '' }) {
  return (
    <img 
      src={logo} 
      alt="DigiDARA Finance Logo" 
      className={`${size} object-contain ${className}`} 
    />
  );
}
