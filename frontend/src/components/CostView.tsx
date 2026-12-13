import React, { useEffect, useState } from 'react';
import { Calculator, FileWarning } from 'lucide-react';
import { apiGet } from '../api';

export const CostView: React.FC = () => {
  const [worksheets, setWorksheets] = useState<string[]>([]);
  const [selectedWs, setSelectedWs] = useState('All');
  const [items, setItems] = useState<any[]>([]);
  const [findings, setFindings] = useState<any[]>([]);

  useEffect(() => {
    apiGet<{ findings: any[] }>('/api/cost/findings').then((r) => setFindings(r.findings));
  }, []);

  useEffect(() => {
    const q = selectedWs !== 'All' ? `?worksheet=${encodeURIComponent(selectedWs)}` : '';
    apiGet<{ worksheets: string[]; items: any[] }>(`/api/cost/items${q}`).then((r) => {
      setWorksheets(r.worksheets);
      setItems(r.items);
    });
  }, [selectedWs]);

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-slate-800 bg-[#111827] p-4">
        <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-blue-400">
          <Calculator className="h-4 w-4" /> Cost & Quantity Assurance (BOQ Workbook Audit)
        </div>
        <select value={selectedWs} onChange={(e) => setSelectedWs(e.target.value)} className="rounded border border-slate-700 bg-[#0B0F17] px-2.5 py-1.5 text-xs text-slate-200">
          <option value="All">All Worksheets ({worksheets.length})</option>
          {worksheets.map((w) => <option key={w} value={w}>{w}</option>)}
        </select>
      </div>

      {/* Cost Findings Register */}
      <div className="rounded-lg border border-slate-800 bg-[#111827] p-4 space-y-3">
        <h3 className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-amber-300">
          <FileWarning className="h-4 w-4" /> Cost Issue Register ({findings.length})
        </h3>
        {findings.length === 0 ? (
          <div className="text-xs text-slate-400">
            No Excel BOQ cost findings detected yet. Ingest or upload an Excel cost estimate workbook (.xlsx) to inspect formula errors, missing values, and arithmetic mismatches.
          </div>
        ) : (
          <div className="max-h-96 space-y-2 overflow-y-auto pr-1">
            {findings.slice(0, 150).map((f) => (
              <div key={f.id} className="rounded border border-slate-800 bg-[#0B0F17] p-3 text-xs">
                <div className="flex items-center justify-between">
                  <span className="font-semibold text-red-300">{f.finding_type} • {f.worksheet_name} ({f.cell_reference || '-'})</span>
                  <span className="rounded bg-slate-800 px-2 py-0.5 text-[10px] text-slate-300">{f.severity}</span>
                </div>
                <div className="mt-1 text-slate-200">{f.description}</div>
                {f.calculation_details && <div className="mt-0.5 font-mono text-[11px] text-slate-400">{f.calculation_details}</div>}
              </div>
            ))}
            {findings.length > 150 && (
              <div className="py-2 text-center text-[11px] text-slate-400">
                Showing first 150 of {findings.length} cost findings. Export Cost Assurance Report for the full register.
              </div>
            )}
          </div>
        )}
      </div>

      {/* BOQ Items Table */}
      <div className="overflow-x-auto rounded-lg border border-slate-800 bg-[#111827]">
        <table className="w-full text-left text-xs">
          <thead className="border-b border-slate-800 bg-slate-900/70 text-slate-400">
            <tr>
              <th className="px-4 py-2.5">Worksheet</th>
              <th className="px-4 py-2.5">Row</th>
              <th className="px-4 py-2.5">Description</th>
              <th className="px-4 py-2.5">Unit</th>
              <th className="px-4 py-2.5">Qty</th>
              <th className="px-4 py-2.5">Rate</th>
              <th className="px-4 py-2.5">Amount</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-800/80">
            {items.length === 0 ? (
              <tr>
                <td colSpan={7} className="px-4 py-8 text-center text-slate-400">No BOQ items extracted yet.</td>
              </tr>
            ) : (
              items.map((it) => (
                <tr key={it.id} className="hover:bg-slate-800/30">
                  <td className="px-4 py-2 font-mono text-slate-400">{it.worksheet_name}</td>
                  <td className="px-4 py-2 font-mono text-slate-400">{it.row_number}</td>
                  <td className="px-4 py-2 text-slate-200">{it.description}</td>
                  <td className="px-4 py-2 text-slate-400">{it.unit || '-'}</td>
                  <td className="px-4 py-2 font-mono text-slate-200">{it.quantity ?? '-'}</td>
                  <td className="px-4 py-2 font-mono text-slate-200">{it.rate ?? '-'}</td>
                  <td className="px-4 py-2 font-mono text-slate-200">{it.amount ?? '-'}</td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
};
