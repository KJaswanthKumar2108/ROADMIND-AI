import React from 'react';

export const BrandLogo: React.FC<{ compact?: boolean }> = ({ compact = false }) => (
  <div className="flex items-center gap-2.5 select-none">
    <div className="relative flex h-8 w-8 items-center justify-center rounded-md bg-blue-600/15 border border-blue-500/40">
      <svg viewBox="0 0 32 32" className="h-5 w-5" fill="none">
        <path d="M6 26L13 6H19L26 26" stroke="#3B82F6" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round" />
        <path d="M16 9V13M16 16.5V20.5M16 24V26" stroke="#F59E0B" strokeWidth="2" strokeLinecap="round" />
        <circle cx="16" cy="6" r="2" fill="#3B82F6" />
      </svg>
    </div>
    {!compact && (
      <div className="leading-tight">
        <div className="text-sm font-bold tracking-wider text-slate-100">
          ROADMIND <span className="text-blue-400">AI</span>
        </div>
        <div className="text-[10px] font-medium uppercase tracking-widest text-slate-400">
          NHAI Intelligence OS
        </div>
      </div>
    )}
  </div>
);
