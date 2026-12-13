import React, { useEffect, useState } from 'react';
import { Download, MessageSquare, ShieldAlert } from 'lucide-react';
import { apiGet, apiPatch, apiPost } from '../api';

interface Finding {
  id: number;
  finding_code: string;
  title: string;
  category: string;
  classification: string;
  severity: string;
  confidence: string;
  status: string;
  description: string;
  relevant_chainage: string | null;
  why_it_matters: string;
  recommended_action: string;
  source_doc_a: string | null;
  source_page_a: number | null;
  source_evidence_a: string | null;
  source_doc_b: string | null;
  source_page_b: number | null;
  source_evidence_b: string | null;
  detected_at: string;
}

const SEV_CLS: Record<string, string> = {
  Critical: 'bg-red-500/15 text-red-300 border-red-500/30',
  High: 'bg-orange-500/15 text-orange-300 border-orange-500/30',
  Medium: 'bg-amber-500/15 text-amber-300 border-amber-500/30',
  Low: 'bg-blue-500/15 text-blue-300 border-blue-500/30',
  Informational: 'bg-slate-700/60 text-slate-300 border-slate-600',
};

export const AuditView: React.FC = () => {
  const [findings, setFindings] = useState<Finding[]>([]);
  const [selected, setSelected] = useState<Finding | null>(null);
  const [comments, setComments] = useState<Array<{ id: number; author: string; comment_text: string; created_at: string }>>([]);
  const [commentText, setCommentText] = useState('');
  const [sevFilter, setSevFilter] = useState('All');
  const [statusFilter, setStatusFilter] = useState('All');

  const loadFindings = () => {
    const p = new URLSearchParams();
    if (sevFilter !== 'All') p.set('severity', sevFilter);
    if (statusFilter !== 'All') p.set('status', statusFilter);
    apiGet<{ findings: Finding[] }>(`/api/findings?${p.toString()}`).then((r) => {
      setFindings(r.findings);
      if (r.findings.length > 0 && !selected) setSelected(r.findings[0]);
    });
  };

  useEffect(() => {
    loadFindings();
  }, [sevFilter, statusFilter]);

  useEffect(() => {
    if (selected) {
      apiGet<{ finding: Finding; comments: any[] }>(`/api/findings/${selected.id}`).then((r) => {
        setComments(r.comments);
      });
    }
  }, [selected?.id]);

  const updateStatus = async (status: string) => {
    if (!selected) return;
    const upd = await apiPatch<Finding>(`/api/findings/${selected.id}`, { status });
    setSelected(upd);
    loadFindings();
  };

  const submitComment = async () => {
    if (!selected || !commentText.trim()) return;
    await apiPost(`/api/findings/${selected.id}/comments`, { author: 'NHAI Review Engineer', comment_text: commentText.trim() });
    setCommentText('');
    const r = await apiGet<{ comments: any[] }>(`/api/findings/${selected.id}`);
    setComments(r.comments);
  };

  const exportAuditCsv = async () => {
    const res = await apiPost<any>('/api/reports/generate', { report_type: 'Engineering Discrepancy Report', format: 'csv' });
    window.open(res.download_url, '_blank');
  };

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-slate-800 bg-[#111827] p-4">
        <div className="flex items-center gap-2">
          <ShieldAlert className="h-4 w-4 text-amber-400" />
          <h2 className="text-sm font-semibold text-slate-100">Cross-Document Engineering Audit Engine</h2>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <select value={sevFilter} onChange={(e) => setSevFilter(e.target.value)} className="rounded border border-slate-700 bg-[#0B0F17] px-2.5 py-1.5 text-xs text-slate-200">
            <option value="All">All Severities</option>
            <option value="Critical">Critical</option>
            <option value="High">High</option>
            <option value="Medium">Medium</option>
            <option value="Low">Low</option>
          </select>
          <select value={statusFilter} onChange={(e) => setStatusFilter(e.target.value)} className="rounded border border-slate-700 bg-[#0B0F17] px-2.5 py-1.5 text-xs text-slate-200">
            <option value="All">All Statuses</option>
            <option value="Open">Open</option>
            <option value="Under review">Under review</option>
            <option value="Verified">Verified</option>
            <option value="Rejected">Rejected</option>
            <option value="Resolved">Resolved</option>
          </select>
          <button onClick={exportAuditCsv} className="flex items-center gap-1.5 rounded border border-slate-700 bg-slate-800 px-3 py-1.5 text-xs text-slate-200 hover:bg-slate-700">
            <Download className="h-3.5 w-3.5" /> Export CSV
          </button>
        </div>
      </div>

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-12">
        <div className="lg:col-span-5 space-y-2">
          {findings.map((f) => (
            <button
              key={f.id}
              onClick={() => setSelected(f)}
              className={`w-full rounded-lg border p-3.5 text-left transition ${
                selected?.id === f.id ? 'border-blue-500 bg-blue-600/10' : 'border-slate-800 bg-[#111827] hover:border-slate-700'
              }`}
            >
              <div className="flex items-center justify-between gap-2">
                <span className="font-mono text-xs font-bold text-blue-400">{f.finding_code}</span>
                <div className="flex items-center gap-1.5">
                  <span className={`rounded border px-1.5 py-0.5 text-[10px] font-semibold ${SEV_CLS[f.severity] || SEV_CLS.Medium}`}>{f.severity}</span>
                  <span className="rounded bg-slate-800 px-1.5 py-0.5 text-[10px] text-slate-300">{f.status}</span>
                </div>
              </div>
              <div className="mt-1.5 text-xs font-semibold text-slate-100">{f.title}</div>
              <div className="mt-1 text-[11px] text-slate-400">{f.category} • {f.relevant_chainage || 'Corridor-wide'}</div>
            </button>
          ))}
        </div>

        <div className="lg:col-span-7 rounded-lg border border-slate-800 bg-[#111827] p-5">
          {selected ? (
            <div className="space-y-4">
              <div className="flex flex-wrap items-start justify-between gap-3 border-b border-slate-800 pb-3">
                <div>
                  <div className="flex items-center gap-2">
                    <span className="font-mono text-xs font-bold text-blue-400">{selected.finding_code}</span>
                    <span className="rounded bg-slate-800 px-2 py-0.5 text-[10px] font-medium text-slate-300">{selected.classification}</span>
                    <span className="text-[11px] text-slate-400">Confidence: {selected.confidence}</span>
                  </div>
                  <h3 className="mt-1 text-base font-bold text-slate-100">{selected.title}</h3>
                </div>
                <select
                  value={selected.status}
                  onChange={(e) => updateStatus(e.target.value)}
                  className="rounded border border-blue-500/40 bg-[#0B0F17] px-2.5 py-1.5 text-xs font-semibold text-blue-300"
                >
                  <option value="Open">Open</option>
                  <option value="Under review">Under review</option>
                  <option value="Verified">Verified</option>
                  <option value="Rejected">Rejected</option>
                  <option value="Resolved">Resolved</option>
                </select>
              </div>

              <div className="text-xs leading-relaxed text-slate-200">{selected.description}</div>

              <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                <div className="rounded border border-slate-800 bg-[#0B0F17] p-3">
                  <div className="text-[11px] font-semibold uppercase text-blue-400">Source A: {selected.source_doc_a} {selected.source_page_a ? `(p.${selected.source_page_a})` : ''}</div>
                  <p className="mt-1.5 text-xs text-slate-300">{selected.source_evidence_a || 'No excerpt captured.'}</p>
                </div>
                <div className="rounded border border-slate-800 bg-[#0B0F17] p-3">
                  <div className="text-[11px] font-semibold uppercase text-amber-400">Source B: {selected.source_doc_b} {selected.source_page_b ? `(p.${selected.source_page_b})` : ''}</div>
                  <p className="mt-1.5 text-xs text-slate-300">{selected.source_evidence_b || 'No secondary excerpt captured.'}</p>
                </div>
              </div>

              <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 text-xs">
                <div className="rounded border border-slate-800 bg-[#0B0F17] p-3">
                  <div className="font-semibold text-slate-300">Why It Matters</div>
                  <p className="mt-1 text-slate-400">{selected.why_it_matters}</p>
                </div>
                <div className="rounded border border-slate-800 bg-[#0B0F17] p-3">
                  <div className="font-semibold text-slate-300">Recommended Verification Action</div>
                  <p className="mt-1 text-slate-400">{selected.recommended_action}</p>
                </div>
              </div>

              <div className="border-t border-slate-800 pt-3">
                <div className="mb-2 flex items-center gap-1.5 text-xs font-semibold text-slate-300">
                  <MessageSquare className="h-3.5 w-3.5" /> Engineer Review Notes ({comments.length})
                </div>
                <div className="space-y-2 max-h-40 overflow-y-auto mb-3">
                  {comments.map((c) => (
                    <div key={c.id} className="rounded border border-slate-800 bg-[#0B0F17] p-2.5 text-xs">
                      <div className="font-semibold text-slate-300">{c.author}</div>
                      <div className="mt-0.5 text-slate-400">{c.comment_text}</div>
                    </div>
                  ))}
                </div>
                <div className="flex gap-2">
                  <input
                    value={commentText}
                    onChange={(e) => setCommentText(e.target.value)}
                    placeholder="Add engineering review comment..."
                    className="flex-1 rounded border border-slate-700 bg-[#0B0F17] px-3 py-1.5 text-xs text-slate-100"
                  />
                  <button onClick={submitComment} className="rounded bg-blue-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-blue-500">
                    Post Note
                  </button>
                </div>
              </div>
            </div>
          ) : (
            <div className="py-12 text-center text-xs text-slate-400">Select an audit finding to investigate supporting evidence.</div>
          )}
        </div>
      </div>
    </div>
  );
};
