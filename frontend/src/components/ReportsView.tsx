import React, { useEffect, useState } from 'react';
import { ClipboardList, Download, FileText } from 'lucide-react';
import { apiGet, apiPost } from '../api';

const REPORT_TYPES = [
  'Executive Project Summary',
  'Project Intelligence Report',
  'Engineering Discrepancy Report',
  'Chainage-Wise Report',
  'Construction Inspection Report',
  'Cost Assurance Report',
  'Environmental Compliance Report',
];

export const ReportsView: React.FC = () => {
  const [reports, setReports] = useState<any[]>([]);
  const [logs, setLogs] = useState<any[]>([]);
  const [reportType, setReportType] = useState(REPORT_TYPES[0]);
  const [format, setFormat] = useState<'pdf' | 'csv'>('pdf');
  const [generating, setGenerating] = useState(false);

  const load = () => {
    apiGet<{ reports: any[] }>('/api/reports').then((r) => setReports(r.reports));
    apiGet<{ logs: any[] }>('/api/audit-logs?limit=50').then((r) => setLogs(r.logs));
  };

  useEffect(() => { load(); }, []);

  const handleGenerate = async () => {
    setGenerating(true);
    try {
      await apiPost('/api/reports/generate', { report_type: reportType, format });
      load();
    } finally {
      setGenerating(false);
    }
  };

  return (
    <div className="space-y-5">
      <div className="rounded-lg border border-slate-800 bg-[#111827] p-4 space-y-3">
        <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-blue-400">
          <FileText className="h-4 w-4" /> Compliance & Engineering Report Generator
        </div>
        <div className="flex flex-wrap items-center gap-3">
          <select value={reportType} onChange={(e) => setReportType(e.target.value)} className="rounded border border-slate-700 bg-[#0B0F17] px-3 py-2 text-xs text-slate-200">
            {REPORT_TYPES.map((t) => <option key={t} value={t}>{t}</option>)}
          </select>
          <select value={format} onChange={(e) => setFormat(e.target.value as 'pdf' | 'csv')} className="rounded border border-slate-700 bg-[#0B0F17] px-3 py-2 text-xs text-slate-200">
            <option value="pdf">PDF (Branded)</option>
            <option value="csv">CSV (Tabular)</option>
          </select>
          <button onClick={handleGenerate} disabled={generating} className="rounded bg-blue-600 px-4 py-2 text-xs font-semibold text-white hover:bg-blue-500 disabled:opacity-50">
            {generating ? 'Generating...' : 'Generate Report'}
          </button>
        </div>
      </div>

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        <div className="rounded-lg border border-slate-800 bg-[#111827] p-4">
          <h3 className="mb-3 text-xs font-semibold uppercase tracking-wider text-slate-300">Generated Reports ({reports.length})</h3>
          <div className="space-y-2 max-h-80 overflow-y-auto">
            {reports.length === 0 ? (
              <div className="text-xs text-slate-400">No reports generated yet.</div>
            ) : (
              reports.map((r) => (
                <div key={r.id} className="flex items-center justify-between rounded border border-slate-800 bg-[#0B0F17] p-3 text-xs">
                  <div>
                    <div className="font-semibold text-slate-200">{r.report_type}</div>
                    <div className="font-mono text-[11px] text-slate-400">{r.filename}</div>
                  </div>
                  <a href={`/api/reports/${r.id}/download`} target="_blank" rel="noreferrer" className="flex items-center gap-1 rounded border border-slate-700 bg-slate-800 px-2.5 py-1 text-slate-200 hover:bg-slate-700">
                    <Download className="h-3.5 w-3.5" /> {r.format.toUpperCase()}
                  </a>
                </div>
              ))
            )}
          </div>
        </div>

        <div className="rounded-lg border border-slate-800 bg-[#111827] p-4">
          <h3 className="mb-3 flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-slate-300">
            <ClipboardList className="h-4 w-4 text-emerald-400" /> System Audit Trail ({logs.length})
          </h3>
          <div className="space-y-2 max-h-80 overflow-y-auto">
            {logs.map((l) => (
              <div key={l.id} className="rounded border border-slate-800 bg-[#0B0F17] p-2.5 text-xs">
                <div className="flex items-center justify-between">
                  <span className="font-mono text-[11px] font-semibold text-blue-400">{l.action}</span>
                  <span className="font-mono text-[10px] text-slate-500">{new Date(l.created_at).toLocaleString()}</span>
                </div>
                <div className="mt-1 text-slate-300">{l.details}</div>
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
};
