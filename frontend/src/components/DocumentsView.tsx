import React, { useEffect, useState } from 'react';
import { Eye, FileText, RefreshCw, Search, Upload } from 'lucide-react';
import { apiGet, apiPost } from '../api';

interface DocItem {
  id: number;
  filename: string;
  file_type: string;
  category: string;
  file_size_bytes: number;
  page_count: number;
  processing_status: string;
  extraction_error: string | null;
  is_uploaded: boolean;
}

const CATEGORIES = [
  'All',
  'DPR',
  'Traffic',
  'Pavement',
  'Technical schedules',
  'TCS',
  'Road furniture',
  'Cost estimates',
  'Presentations',
  'Other',
];

export const DocumentsView: React.FC<{ onOpenDocument: (docId: number, page?: number) => void }> = ({ onOpenDocument }) => {
  const [docs, setDocs] = useState<DocItem[]>([]);
  const [category, setCategory] = useState('All');
  const [query, setQuery] = useState('');
  const [uploading, setUploading] = useState(false);
  const [ingesting, setIngesting] = useState(false);
  const [msg, setMsg] = useState<string | null>(null);

  const loadDocs = () => {
    const params = new URLSearchParams();
    if (category !== 'All') params.set('category', category);
    if (query.trim()) params.set('q', query.trim());
    apiGet<{ documents: DocItem[] }>(`/api/documents?${params.toString()}`).then((r) => setDocs(r.documents));
  };

  useEffect(() => {
    loadDocs();
  }, [category]);

  const handleUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setUploading(true);
    setMsg(null);
    const fd = new FormData();
    fd.append('file', file);
    if (category !== 'All') fd.append('category', category);
    try {
      const res = await apiPost<any>('/api/documents/upload', fd);
      setMsg(`Uploaded and indexed "${res.filename}" (${res.page_count} pages, status: ${res.processing_status}).`);
      loadDocs();
    } catch (err: any) {
      setMsg(`Upload error: ${err.message}`);
    } finally {
      setUploading(false);
      e.target.value = '';
    }
  };

  const handleReingest = async () => {
    setIngesting(true);
    setMsg(null);
    try {
      const res = await apiPost<any>('/api/documents/ingest');
      setMsg(`Ingestion completed: ${res.summary.processed_files} file(s) processed, ${res.summary.missing_resources.length} expected source(s) missing.`);
      loadDocs();
    } catch (err: any) {
      setMsg(`Ingestion error: ${err.message}`);
    } finally {
      setIngesting(false);
    }
  };

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-slate-800 bg-[#111827] p-4">
        <div className="flex flex-wrap items-center gap-2">
          <div className="relative">
            <Search className="absolute left-2.5 top-2 h-3.5 w-3.5 text-slate-400" />
            <input
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              onKeyDown={(e) => e.key === 'Enter' && loadDocs()}
              placeholder="Search filenames & extracted text..."
              className="w-64 rounded border border-slate-700 bg-[#0B0F17] py-1.5 pl-8 pr-3 text-xs text-slate-100 focus:border-blue-500 focus:outline-none"
            />
          </div>
          <button onClick={loadDocs} className="rounded bg-slate-800 px-3 py-1.5 text-xs font-medium text-slate-200 hover:bg-slate-700">
            Search
          </button>
        </div>

        <div className="flex items-center gap-2">
          <button
            onClick={handleReingest}
            disabled={ingesting}
            className="flex items-center gap-1.5 rounded border border-slate-700 bg-slate-800 px-3 py-1.5 text-xs font-medium text-slate-200 hover:bg-slate-700 disabled:opacity-50"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${ingesting ? 'animate-spin' : ''}`} /> Scan NHAI Source Dir
          </button>
          <label className="flex cursor-pointer items-center gap-1.5 rounded bg-blue-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-blue-500">
            <Upload className="h-3.5 w-3.5" /> {uploading ? 'Uploading...' : 'Upload Document'}
            <input type="file" className="hidden" accept=".pdf,.xlsx,.xls,.pptx,.png,.jpg,.jpeg,.csv" onChange={handleUpload} />
          </label>
        </div>
      </div>

      {msg && (
        <div className="rounded border border-blue-500/30 bg-blue-500/10 px-4 py-2.5 text-xs text-blue-200">
          {msg}
        </div>
      )}

      <div className="flex flex-wrap gap-1.5">
        {CATEGORIES.map((c) => (
          <button
            key={c}
            onClick={() => setCategory(c)}
            className={`rounded px-2.5 py-1 text-xs font-medium transition ${
              category === c ? 'bg-blue-600 text-white' : 'border border-slate-800 bg-[#111827] text-slate-400 hover:text-slate-200'
            }`}
          >
            {c}
          </button>
        ))}
      </div>

      <div className="overflow-x-auto rounded-lg border border-slate-800 bg-[#111827]">
        <table className="w-full text-left text-xs">
          <thead className="border-b border-slate-800 bg-slate-900/70 text-slate-400">
            <tr>
              <th className="px-4 py-3 font-medium">Document</th>
              <th className="px-4 py-3 font-medium">Category</th>
              <th className="px-4 py-3 font-medium">Type</th>
              <th className="px-4 py-3 font-medium">Pages</th>
              <th className="px-4 py-3 font-medium">Status</th>
              <th className="px-4 py-3 font-medium text-right">Action</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-800/80">
            {docs.length === 0 ? (
              <tr>
                <td colSpan={6} className="px-4 py-10 text-center text-slate-400">
                  No documents indexed in this category yet. Upload a PDF/XLSX/PPTX/image or place NHAI source archives in <code className="font-mono">data/nhai-source/</code>.
                </td>
              </tr>
            ) : (
              docs.map((d) => (
                <tr key={d.id} className="hover:bg-slate-800/30">
                  <td className="px-4 py-3 font-medium text-slate-200">
                    <div className="flex items-center gap-2">
                      <FileText className="h-4 w-4 text-blue-400" />
                      <span>{d.filename}</span>
                    </div>
                  </td>
                  <td className="px-4 py-3 text-slate-300">{d.category}</td>
                  <td className="px-4 py-3 font-mono uppercase text-slate-400">{d.file_type}</td>
                  <td className="px-4 py-3 font-mono text-slate-300">{d.page_count}</td>
                  <td className="px-4 py-3">
                    <span
                      className={`rounded px-2 py-0.5 text-[10px] font-semibold uppercase ${
                        d.processing_status === 'processed'
                          ? 'bg-emerald-500/15 text-emerald-300'
                          : d.processing_status === 'error'
                          ? 'bg-red-500/15 text-red-300'
                          : 'bg-amber-500/15 text-amber-300'
                      }`}
                    >
                      {d.processing_status}
                    </span>
                  </td>
                  <td className="px-4 py-3 text-right">
                    <button
                      onClick={() => onOpenDocument(d.id, 1)}
                      className="inline-flex items-center gap-1 rounded border border-slate-700 bg-slate-800 px-2.5 py-1 text-xs text-slate-200 hover:bg-slate-700"
                    >
                      <Eye className="h-3.5 w-3.5" /> Inspect
                    </button>
                  </td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
};
