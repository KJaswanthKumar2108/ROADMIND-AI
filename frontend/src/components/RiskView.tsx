import React, { useEffect, useState } from 'react';
import { RefreshCw, TrendingUp } from 'lucide-react';
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import { apiGet, apiPost } from '../api';

export const RiskView: React.FC = () => {
  const [risks, setRisks] = useState<any[]>([]);
  const [loading, setLoading] = useState(false);

  const load = () => apiGet<{ risks: any[] }>('/api/risks').then((r) => setRisks(r.risks));
  useEffect(() => { load(); }, []);

  const recompute = async () => {
    setLoading(true);
    await apiPost('/api/risks/analyze');
    await load();
    setLoading(false);
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-slate-800 bg-[#111827] p-4">
        <div>
          <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-blue-400">
            <TrendingUp className="h-4 w-4" /> Predictive Infrastructure Risk Prioritization
          </div>
          <p className="mt-1 text-xs text-slate-400">
            Deterministic, explainable investigation priority scoring. Clearly distinguished from certified structural or pavement safety assessment.
          </p>
        </div>
        <button onClick={recompute} disabled={loading} className="flex items-center gap-1.5 rounded bg-blue-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-blue-500">
          <RefreshCw className={`h-3.5 w-3.5 ${loading ? 'animate-spin' : ''}`} /> Recompute Risk Scores
        </button>
      </div>

      <div className="rounded-lg border border-slate-800 bg-[#111827] p-4">
        <h3 className="mb-3 text-xs font-semibold uppercase tracking-wider text-slate-300">Risk Priority Scores (0–100)</h3>
        <div className="h-60">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={risks} layout="vertical" margin={{ left: 40 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="#1F2937" />
              <XAxis type="number" domain={[0, 100]} tick={{ fill: '#94A3B8', fontSize: 11 }} />
              <YAxis dataKey="risk_category" type="category" width={210} tick={{ fill: '#CBD5E1', fontSize: 11 }} />
              <Tooltip contentStyle={{ backgroundColor: '#0F172A', borderColor: '#334155', fontSize: 12 }} />
              <Bar dataKey="risk_score" name="Priority Score" fill="#F59E0B" radius={[0, 4, 4, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </div>
      </div>

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        {risks.map((r) => (
          <div key={r.id} className="rounded-lg border border-slate-800 bg-[#111827] p-4 space-y-2.5 text-xs">
            <div className="flex items-center justify-between">
              <span className="font-semibold text-slate-100">{r.risk_category}</span>
              <span className={`rounded px-2 py-0.5 font-mono text-[11px] font-bold ${r.risk_level === 'High' ? 'bg-red-500/15 text-red-300' : 'bg-amber-500/15 text-amber-300'}`}>
                Score: {r.risk_score} ({r.risk_level})
              </span>
            </div>
            <div className="font-mono text-[11px] text-blue-400">Chainage: {r.chainage}</div>
            <ul className="space-y-1 text-slate-300">
              {r.contributing_factors.map((f: string, idx: number) => <li key={idx}>• {f}</li>)}
            </ul>
            <div className="rounded border border-slate-800 bg-[#0B0F17] p-2.5 text-[11px] text-slate-400">
              <strong className="text-slate-300">Data Limitations:</strong> {r.data_limitations}
            </div>
            <div className="text-[11px] text-emerald-300">
              <strong>Recommended Investigation:</strong> {r.recommended_investigation}
            </div>
          </div>
        ))}
      </div>
    </div>
  );
};
