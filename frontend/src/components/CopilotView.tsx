import React, { useState } from 'react';
import { Bot, Copy, ExternalLink, Send, ShieldAlert, Sparkles } from 'lucide-react';
import { apiPost } from '../api';

interface Citation {
  document_id: number;
  filename: string;
  page_number: number | null;
  excerpt: string;
  relevance_score: number;
}

interface ChatMessage {
  role: 'user' | 'assistant';
  content: string;
  confidence?: string;
  ai_provider?: string;
  used_fallback?: boolean;
  detected_chainages?: string[];
  citations?: Citation[];
  uncertainty_note?: string | null;
}

const SUGGESTED_PROMPTS = [
  'What is the total project length and design chainage range?',
  'What TCS applies to chainage 120+620?',
  'Find all proposed retaining-wall locations.',
  'What are the pavement design parameters and design CBR?',
  'Find inconsistencies between the DPR and technical schedules.',
  'What environmental considerations are mentioned for Shoolpaneshwar?',
];

export const CopilotView: React.FC<{ onOpenDocument: (docId: number, page?: number) => void }> = ({ onOpenDocument }) => {
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [input, setInput] = useState('');
  const [chainageFilter, setChainageFilter] = useState('');
  const [loading, setLoading] = useState(false);

  const sendQuery = async (text?: string) => {
    const q = (text ?? input).trim();
    if (!q || loading) return;
    if (!text) setInput('');
    const nextHistory = [...messages, { role: 'user' as const, content: q }];
    setMessages(nextHistory);
    setLoading(true);
    try {
      const res = await apiPost<any>('/api/copilot/chat', {
        query: q,
        history: nextHistory.map((m) => ({ role: m.role, content: m.content })),
        chainage_filter: chainageFilter.trim() || null,
      });
      setMessages((prev) => [
        ...prev,
        {
          role: 'assistant',
          content: res.answer,
          confidence: res.confidence,
          ai_provider: res.ai_provider,
          used_fallback: res.used_fallback,
          detected_chainages: res.detected_chainages,
          citations: res.citations,
          uncertainty_note: res.uncertainty_note,
        },
      ]);
    } catch (e: any) {
      setMessages((prev) => [...prev, { role: 'assistant', content: `Error: ${e.message}`, confidence: 'Low' }]);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="flex h-[calc(100vh-8.5rem)] flex-col rounded-lg border border-slate-800 bg-[#111827]">
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-800 px-5 py-3">
        <div className="flex items-center gap-2">
          <Sparkles className="h-4 w-4 text-blue-400" />
          <h2 className="text-sm font-semibold text-slate-100">AI Engineering Copilot (Retrieval-Grounded)</h2>
        </div>
        <div className="flex items-center gap-2">
          <input
            value={chainageFilter}
            onChange={(e) => setChainageFilter(e.target.value)}
            placeholder="Optional chainage filter (e.g. 124+000)"
            className="rounded border border-slate-700 bg-[#0B0F17] px-2.5 py-1 font-mono text-xs text-slate-200 focus:border-blue-500 focus:outline-none"
          />
        </div>
      </div>

      <div className="flex-1 overflow-y-auto p-5 space-y-4">
        {messages.length === 0 && (
          <div className="mx-auto max-w-3xl space-y-4 py-6">
            <div className="text-center">
              <Bot className="mx-auto h-9 w-9 text-blue-400" />
              <h3 className="mt-2 text-base font-semibold text-slate-100">NH-753B Cross-Document Engineering Copilot</h3>
              <p className="mt-1 text-xs text-slate-400">
                Retrieves indexed project documents before answering. Every source-based claim is linked to its document and page number.
              </p>
            </div>
            <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
              {SUGGESTED_PROMPTS.map((p) => (
                <button
                  key={p}
                  onClick={() => sendQuery(p)}
                  className="rounded border border-slate-800 bg-[#0B0F17] p-3 text-left text-xs text-slate-300 transition hover:border-blue-500/50 hover:text-white"
                >
                  {p}
                </button>
              ))}
            </div>
          </div>
        )}

        {messages.map((m, idx) => (
          <div key={idx} className={`flex ${m.role === 'user' ? 'justify-end' : 'justify-start'}`}>
            <div
              className={`max-w-3xl rounded-lg border p-4 text-xs leading-relaxed ${
                m.role === 'user'
                  ? 'border-blue-500/40 bg-blue-600/20 text-slate-100'
                  : 'border-slate-800 bg-[#0B0F17] text-slate-200'
              }`}
            >
              {m.role === 'assistant' && (
                <div className="mb-2 flex flex-wrap items-center justify-between gap-2 border-b border-slate-800 pb-2">
                  <div className="flex items-center gap-2">
                    <span className="rounded bg-slate-800 px-2 py-0.5 font-mono text-[10px] text-slate-300">
                      {m.ai_provider || 'AI Copilot'}
                    </span>
                    {m.confidence && (
                      <span className="rounded bg-blue-500/15 px-2 py-0.5 text-[10px] font-semibold text-blue-300">
                        Confidence: {m.confidence}
                      </span>
                    )}
                    {m.detected_chainages && m.detected_chainages.length > 0 && (
                      <span className="font-mono text-[10px] text-amber-300">
                        Chainages: {m.detected_chainages.join(', ')}
                      </span>
                    )}
                  </div>
                  <button
                    onClick={() => navigator.clipboard.writeText(m.content)}
                    className="flex items-center gap-1 text-[11px] text-slate-400 hover:text-white"
                  >
                    <Copy className="h-3 w-3" /> Copy
                  </button>
                </div>
              )}

              <div className="whitespace-pre-wrap">{m.content}</div>

              {m.uncertainty_note && (
                <div className="mt-3 flex items-start gap-2 rounded border border-amber-500/30 bg-amber-500/10 p-2.5 text-[11px] text-amber-200">
                  <ShieldAlert className="mt-0.5 h-3.5 w-3.5 shrink-0" />
                  <span>{m.uncertainty_note}</span>
                </div>
              )}

              {m.citations && m.citations.length > 0 && (
                <div className="mt-3 space-y-1.5 border-t border-slate-800 pt-2.5">
                  <div className="text-[11px] font-semibold uppercase tracking-wider text-slate-400">Source Citations</div>
                  {m.citations.map((c, cIdx) => (
                    <button
                      key={cIdx}
                      onClick={() => onOpenDocument(c.document_id, c.page_number || 1)}
                      className="flex w-full items-start justify-between gap-2 rounded border border-slate-800 bg-[#111827] p-2 text-left hover:border-blue-500/50"
                    >
                      <div>
                        <div className="font-medium text-blue-400">
                          {c.filename} {c.page_number ? `• Page ${c.page_number}` : ''}
                        </div>
                        <div className="mt-0.5 line-clamp-2 text-[11px] text-slate-400">{c.excerpt}</div>
                      </div>
                      <ExternalLink className="h-3.5 w-3.5 shrink-0 text-slate-400" />
                    </button>
                  ))}
                </div>
              )}
            </div>
          </div>
        ))}
        {loading && <div className="text-xs text-slate-400">Retrieving indexed NH-753B evidence...</div>}
      </div>

      <div className="border-t border-slate-800 p-3">
        <div className="flex gap-2">
          <input
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={(e) => e.key === 'Enter' && sendQuery()}
            placeholder="Ask an engineering question about NH-753B, chainages, TCS, Schedule A-D, pavement, or BOQ..."
            className="flex-1 rounded border border-slate-700 bg-[#0B0F17] px-3 py-2 text-xs text-slate-100 focus:border-blue-500 focus:outline-none"
          />
          <button
            onClick={() => sendQuery()}
            disabled={loading || !input.trim()}
            className="flex items-center gap-1.5 rounded bg-blue-600 px-4 py-2 text-xs font-semibold text-white hover:bg-blue-500 disabled:opacity-50"
          >
            <Send className="h-3.5 w-3.5" /> Send
          </button>
        </div>
      </div>
    </div>
  );
};
