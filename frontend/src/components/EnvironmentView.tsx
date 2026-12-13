import React, { useEffect, useState } from 'react';
import { Leaf, Plus, ShieldCheck } from 'lucide-react';
import { apiGet, apiPost } from '../api';

export const EnvironmentView: React.FC = () => {
  const [obligations, setObligations] = useState<any[]>([]);
  const [showAdd, setShowAdd] = useState(false);
  const [form, setForm] = useState({
    category: 'Wildlife Sanctuary & Eco-Sensitive Zone',
    obligation: '',
    source_filename: 'DPR / Technical Schedule',
    relevant_chainage: 'Corridor-wide',
    evidence_excerpt: '',
    verification_requirement: 'Upload NBWL / Forest Clearance compliance proof',
  });
  const [evModalId, setEvModalId] = useState<number | null>(null);
  const [evNote, setEvNote] = useState('');

  const load = () => apiGet<{ obligations: any[] }>('/api/environmental/obligations').then((r) => setObligations(r.obligations));
  useEffect(() => { load(); }, []);

  const addObligation = async (e: React.FormEvent) => {
    e.preventDefault();
    await apiPost('/api/environmental/obligations', form);
    setShowAdd(false);
    setForm({ ...form, obligation: '', evidence_excerpt: '' });
    load();
  };

  const submitEvidence = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!evModalId) return;
    await apiPost(`/api/environmental/obligations/${evModalId}/evidence`, {
      submitted_by: 'Environmental Officer',
      evidence_note: evNote,
      new_status: 'Compliance Evidence Recorded',
    });
    setEvModalId(null);
    setEvNote('');
    load();
  };

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-slate-800 bg-[#111827] p-4">
        <div>
          <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-emerald-400">
            <Leaf className="h-4 w-4" /> Environmental Intelligence & Obligation Register
          </div>
          <p className="mt-1 text-xs text-slate-400">
            Tracks DPR/schedule environmental obligations (Shoolpaneshwar Wildlife Sanctuary, forest areas, tree plantation, rainwater harvesting). Clearance statuses are never fabricated.
          </p>
        </div>
        <button onClick={() => setShowAdd(!showAdd)} className="flex items-center gap-1.5 rounded bg-emerald-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-emerald-500">
          <Plus className="h-3.5 w-3.5" /> Add Obligation
        </button>
      </div>

      {showAdd && (
        <form onSubmit={addObligation} className="rounded-lg border border-slate-800 bg-[#111827] p-4 space-y-3 text-xs">
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <input required placeholder="Category (e.g. Forest Clearance)" value={form.category} onChange={(e) => setForm({ ...form, category: e.target.value })} className="rounded border border-slate-700 bg-[#0B0F17] px-3 py-1.5 text-slate-100" />
            <input required placeholder="Source document" value={form.source_filename} onChange={(e) => setForm({ ...form, source_filename: e.target.value })} className="rounded border border-slate-700 bg-[#0B0F17] px-3 py-1.5 text-slate-100" />
            <input required placeholder="Obligation description" value={form.obligation} onChange={(e) => setForm({ ...form, obligation: e.target.value })} className="rounded border border-slate-700 bg-[#0B0F17] px-3 py-1.5 text-slate-100 sm:col-span-2" />
            <input required placeholder="Evidence excerpt from source" value={form.evidence_excerpt} onChange={(e) => setForm({ ...form, evidence_excerpt: e.target.value })} className="rounded border border-slate-700 bg-[#0B0F17] px-3 py-1.5 text-slate-100 sm:col-span-2" />
          </div>
          <button type="submit" className="rounded bg-blue-600 px-4 py-1.5 font-semibold text-white">Save Obligation</button>
        </form>
      )}

      <div className="space-y-3">
        {obligations.length === 0 ? (
          <div className="rounded-lg border border-slate-800 bg-[#111827] p-8 text-center text-xs text-slate-400">
            No environmental obligations extracted yet. Ingest the NH-753B DPR or Technical Schedules to auto-extract Shoolpaneshwar Wildlife Sanctuary, forest, and EMP clauses, or add an obligation manually.
          </div>
        ) : (
          obligations.map((o) => (
            <div key={o.id} className="rounded-lg border border-slate-800 bg-[#111827] p-4 text-xs space-y-2">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span className="font-semibold text-emerald-300">{o.category}</span>
                <span className="rounded bg-slate-800 px-2 py-0.5 text-[10px] font-semibold text-amber-300">{o.status}</span>
              </div>
              <div className="text-slate-100 font-medium">{o.obligation}</div>
              <div className="text-slate-400">Source: {o.source_filename} {o.source_page ? `(p.${o.source_page})` : ''} • Chainage: {o.relevant_chainage || 'N/A'}</div>
              <div className="rounded border border-slate-800 bg-[#0B0F17] p-2.5 text-slate-300">{o.evidence_excerpt}</div>
              <div className="flex items-center justify-between pt-1">
                <span className="text-[11px] text-slate-400">Verification: {o.verification_requirement}</span>
                <button onClick={() => setEvModalId(o.id)} className="flex items-center gap-1 rounded border border-slate-700 bg-slate-800 px-2.5 py-1 text-[11px] text-slate-200 hover:bg-slate-700">
                  <ShieldCheck className="h-3.5 w-3.5 text-emerald-400" /> Record Evidence ({o.evidences?.length || 0})
                </button>
              </div>
            </div>
          ))
        )}
      </div>

      {evModalId !== null && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 p-4">
          <form onSubmit={submitEvidence} className="w-full max-w-md rounded-lg border border-slate-700 bg-[#111827] p-5 space-y-3 text-xs">
            <h3 className="text-sm font-semibold text-slate-100">Record Environmental Compliance Evidence</h3>
            <textarea required rows={3} value={evNote} onChange={(e) => setEvNote(e.target.value)} placeholder="Describe compliance evidence / reference letter..." className="w-full rounded border border-slate-700 bg-[#0B0F17] p-2.5 text-slate-100" />
            <div className="flex justify-end gap-2">
              <button type="button" onClick={() => setEvModalId(null)} className="rounded border border-slate-700 px-3 py-1.5 text-slate-300">Cancel</button>
              <button type="submit" className="rounded bg-emerald-600 px-3 py-1.5 font-semibold text-white">Submit Evidence</button>
            </div>
          </form>
        </div>
      )}
    </div>
  );
};
