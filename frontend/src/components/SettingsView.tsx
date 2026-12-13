import React from 'react';
import { Cpu, Database, FolderGit2, Settings } from 'lucide-react';
import { DashboardData } from '../types';

export const SettingsView: React.FC<{ data: DashboardData }> = ({ data }) => {
  return (
    <div className="space-y-5">
      <div className="rounded-lg border border-slate-800 bg-[#111827] p-5 space-y-4">
        <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-blue-400">
          <Settings className="h-4 w-4" /> System & AI Configuration
        </div>
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 text-xs">
          <div className="rounded border border-slate-800 bg-[#0B0F17] p-4 space-y-1.5">
            <div className="flex items-center gap-2 font-semibold text-slate-200"><Cpu className="h-4 w-4 text-blue-400" /> AI Engine Status</div>
            <div className="text-slate-400">Provider: <span className="text-slate-200">{data.ai_status.provider}</span></div>
            <div className="text-slate-400">Model: <span className="font-mono text-slate-200">{data.ai_status.model}</span></div>
            <div className="text-slate-400">Gemini API Key: <span className={data.ai_status.gemini_configured ? 'text-emerald-400' : 'text-amber-300'}>{data.ai_status.gemini_configured ? 'Configured (Server-side)' : 'Not configured — using Deterministic Fallback'}</span></div>
          </div>
          <div className="rounded border border-slate-800 bg-[#0B0F17] p-4 space-y-1.5">
            <div className="flex items-center gap-2 font-semibold text-slate-200"><Database className="h-4 w-4 text-emerald-400" /> Project & Persistence</div>
            <div className="text-slate-400">Active Project: <span className="font-mono text-slate-200">{data.project.code}</span></div>
            <div className="text-slate-400">Corridor: <span className="font-mono text-slate-200">{data.project.start_chainage} – {data.project.end_chainage}</span></div>
            <div className="text-slate-400">Storage: <span className="text-slate-200">SQLite WAL + Local Document Store</span></div>
          </div>
        </div>
      </div>

      <div className="rounded-lg border border-slate-800 bg-[#111827] p-5">
        <div className="mb-3 flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-slate-300">
          <FolderGit2 className="h-4 w-4 text-amber-400" /> NHAI Source Resource Inventory (<code className="font-mono">data/nhai-source/</code>)
        </div>
        <div className="space-y-2 text-xs">
          {data.source_resources.map((s) => (
            <div key={s.id} className="flex flex-wrap items-center justify-between gap-2 rounded border border-slate-800 bg-[#0B0F17] p-3">
              <div>
                <div className="font-mono font-medium text-slate-200">{s.expected_name}</div>
                <div className="text-[11px] text-slate-400">{s.error_message || `Extracted ${s.extracted_file_count} file(s)`}</div>
              </div>
              <span className={`rounded px-2 py-0.5 text-[10px] font-semibold uppercase ${s.status === 'missing' ? 'bg-amber-500/15 text-amber-300' : s.status === 'error' ? 'bg-red-500/15 text-red-300' : 'bg-emerald-500/15 text-emerald-300'}`}>
                {s.status}
              </span>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
};
