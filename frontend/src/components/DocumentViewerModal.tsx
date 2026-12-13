import React, { useEffect, useState } from 'react';
import { X, ChevronLeft, ChevronRight, FileText, Table2, Image as ImageIcon, Download, AlertTriangle } from 'lucide-react';
import { apiGet } from '../api';

interface Props {
  documentId: number;
  initialPage?: number;
  onClose: () => void;
}

interface DocDetail {
  id: number;
  filename: string;
  file_type: string;
  category: string;
  page_count: number;
  processing_status: string;
  extraction_error: string | null;
  pages_preview: Array<{
    page_number: number;
    page_label: string | null;
    extracted_text: string;
    ocr_used: boolean;
    image_url: string | null;
  }>;
  tables: Array<{
    id: number;
    page_number: number | null;
    sheet_name: string | null;
    headers: string[];
    rows: string[][];
    row_count: number;
  }>;
}

export const DocumentViewerModal: React.FC<Props> = ({ documentId, initialPage = 1, onClose }) => {
  const [doc, setDoc] = useState<DocDetail | null>(null);
  const [page, setPage] = useState<number>(initialPage);
  const [tab, setTab] = useState<'text' | 'image' | 'tables' | 'pdf'>('text');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    setLoading(true);
    apiGet<DocDetail>(`/api/documents/${documentId}`)
      .then((d) => {
        setDoc(d);
        setPage(Math.min(Math.max(1, initialPage), Math.max(1, d.pages_preview.length)));
        if (d.file_type === 'image') setTab('image');
      })
      .catch((e) => setError(e.message))
      .finally(() => setLoading(false));
  }, [documentId, initialPage]);

  const currentPage = doc?.pages_preview.find((p) => p.page_number === page) || doc?.pages_preview[0];
  const pageTables = doc?.tables.filter((t) => !t.page_number || t.page_number === page) || [];

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/75 p-4 backdrop-blur-sm">
      <div className="flex h-[88vh] w-full max-w-6xl flex-col rounded-lg border border-slate-700 bg-[#0F1623] shadow-2xl">
        <div className="flex items-center justify-between border-b border-slate-800 px-5 py-3">
          <div className="flex items-center gap-3">
            <FileText className="h-5 w-5 text-blue-400" />
            <div>
              <h3 className="text-sm font-semibold text-slate-100">{doc?.filename || 'Loading document...'}</h3>
              <p className="text-xs text-slate-400">
                {doc ? `${doc.category} • ${doc.file_type.toUpperCase()} • ${doc.page_count} page(s) • Status: ${doc.processing_status}` : ''}
              </p>
            </div>
          </div>
          <div className="flex items-center gap-2">
            {doc && (
              <a
                href={`/api/documents/${doc.id}/file`}
                target="_blank"
                rel="noreferrer"
                className="flex items-center gap-1.5 rounded border border-slate-700 bg-slate-800/70 px-3 py-1.5 text-xs font-medium text-slate-200 hover:bg-slate-700"
              >
                <Download className="h-3.5 w-3.5" /> Original
              </a>
            )}
            <button onClick={onClose} className="rounded p-1.5 text-slate-400 hover:bg-slate-800 hover:text-white">
              <X className="h-5 w-5" />
            </button>
          </div>
        </div>

        {loading && <div className="p-8 text-sm text-slate-400">Loading extracted document intelligence...</div>}
        {error && <div className="p-8 text-sm text-red-400">{error}</div>}

        {doc && !loading && (
          <>
            {doc.extraction_error && (
              <div className="flex items-center gap-2 border-b border-amber-500/30 bg-amber-500/10 px-5 py-2 text-xs text-amber-300">
                <AlertTriangle className="h-4 w-4 shrink-0" />
                <span>Extraction notice: {doc.extraction_error}</span>
              </div>
            )}

            <div className="flex items-center justify-between border-b border-slate-800 bg-[#111827] px-5 py-2">
              <div className="flex gap-1">
                <button
                  onClick={() => setTab('text')}
                  className={`flex items-center gap-1.5 rounded px-3 py-1.5 text-xs font-medium ${tab === 'text' ? 'bg-blue-600 text-white' : 'text-slate-400 hover:bg-slate-800'}`}
                >
                  <FileText className="h-3.5 w-3.5" /> Extracted Text
                </button>
                <button
                  onClick={() => setTab('image')}
                  className={`flex items-center gap-1.5 rounded px-3 py-1.5 text-xs font-medium ${tab === 'image' ? 'bg-blue-600 text-white' : 'text-slate-400 hover:bg-slate-800'}`}
                >
                  <ImageIcon className="h-3.5 w-3.5" /> Rendered Page
                </button>
                <button
                  onClick={() => setTab('tables')}
                  className={`flex items-center gap-1.5 rounded px-3 py-1.5 text-xs font-medium ${tab === 'tables' ? 'bg-blue-600 text-white' : 'text-slate-400 hover:bg-slate-800'}`}
                >
                  <Table2 className="h-3.5 w-3.5" /> Tables ({doc.tables.length})
                </button>
                {doc.file_type === 'pdf' && (
                  <button
                    onClick={() => setTab('pdf')}
                    className={`flex items-center gap-1.5 rounded px-3 py-1.5 text-xs font-medium ${tab === 'pdf' ? 'bg-blue-600 text-white' : 'text-slate-400 hover:bg-slate-800'}`}
                  >
                    Native PDF
                  </button>
                )}
              </div>

              {doc.pages_preview.length > 0 && (
                <div className="flex items-center gap-2 text-xs text-slate-300">
                  <button
                    disabled={page <= 1}
                    onClick={() => setPage((p) => Math.max(1, p - 1))}
                    className="rounded border border-slate-700 p-1 disabled:opacity-40 hover:bg-slate-800"
                  >
                    <ChevronLeft className="h-4 w-4" />
                  </button>
                  <span className="font-mono">
                    {currentPage?.page_label || `Page ${page}`} / {doc.pages_preview.length}
                  </span>
                  <button
                    disabled={page >= doc.pages_preview.length}
                    onClick={() => setPage((p) => Math.min(doc.pages_preview.length, p + 1))}
                    className="rounded border border-slate-700 p-1 disabled:opacity-40 hover:bg-slate-800"
                  >
                    <ChevronRight className="h-4 w-4" />
                  </button>
                </div>
              )}
            </div>

            <div className="flex-1 overflow-auto p-5">
              {tab === 'text' && (
                <pre className="whitespace-pre-wrap font-mono text-xs leading-relaxed text-slate-200 bg-[#0B0F17] p-4 rounded border border-slate-800">
                  {currentPage?.extracted_text || 'No text extracted on this page (may be a scanned drawing or blank sheet).'}
                </pre>
              )}

              {tab === 'image' && (
                <div className="flex justify-center">
                  {currentPage?.image_url ? (
                    <img
                      src={currentPage.image_url}
                      alt={`Page ${page}`}
                      className="max-h-[68vh] rounded border border-slate-700 bg-white"
                    />
                  ) : (
                    <div className="py-12 text-sm text-slate-400">No rendered page image available for this page.</div>
                  )}
                </div>
              )}

              {tab === 'tables' && (
                <div className="space-y-4">
                  {pageTables.length === 0 ? (
                    <div className="text-sm text-slate-400">No structured tables extracted for this page.</div>
                  ) : (
                    pageTables.map((t) => (
                      <div key={t.id} className="overflow-x-auto rounded border border-slate-800">
                        <div className="bg-slate-900 px-3 py-1.5 text-xs font-medium text-slate-300">
                          {t.sheet_name ? `Sheet: ${t.sheet_name}` : `Page ${t.page_number} Table`} ({t.row_count} rows)
                        </div>
                        <table className="w-full text-left text-xs">
                          <thead className="bg-slate-800/70 text-slate-300">
                            <tr>
                              {t.headers.map((h, i) => (
                                <th key={i} className="border-b border-slate-700 px-3 py-2 font-medium">{h || `Col ${i + 1}`}</th>
                              ))}
                            </tr>
                          </thead>
                          <tbody className="divide-y divide-slate-800/70">
                            {t.rows.slice(0, 60).map((r, rIdx) => (
                              <tr key={rIdx} className="hover:bg-slate-800/30">
                                {r.map((cell, cIdx) => (
                                  <td key={cIdx} className="px-3 py-1.5 text-slate-300">{cell}</td>
                                ))}
                              </tr>
                            ))}
                          </tbody>
                        </table>
                      </div>
                    ))
                  )}
                </div>
              )}

              {tab === 'pdf' && doc.file_type === 'pdf' && (
                <iframe
                  src={`/api/documents/${doc.id}/file#page=${page}`}
                  title={doc.filename}
                  className="h-[68vh] w-full rounded border border-slate-800 bg-white"
                />
              )}
            </div>
          </>
        )}
      </div>
    </div>
  );
};
