import React, { useEffect, useState } from 'react';
import { Compass, Info, Layers, Search, ZoomIn, ZoomOut, FileText } from 'lucide-react';
import { apiGet } from '../api';

interface Segment {
  id: number;
  sequence_no: number;
  start_chainage: string;
  end_chainage: string;
  start_chainage_m: number;
  end_chainage_m: number;
  length_m: number;
  tcs_id: string;
  carriageway_config: string | null;
  median_info: string | null;
  shoulder_info: string | null;
  service_road_info: string | null;
  remarks: string | null;
  source_document_id: number | null;
  source_filename: string | null;
  source_page: number | null;
  data_provenance: string;
}

interface Asset {
  id: number;
  asset_type: string;
  asset_name: string;
  chainage: string | null;
  chainage_m: number | null;
  source_filename: string | null;
  source_page: number | null;
}

interface CorridorResponse {
  corridor: {
    start_chainage: string;
    end_chainage: string;
    start_chainage_m: number;
    end_chainage_m: number;
    design_length_km: number;
    expected_tcs_intervals: number;
    gis_mode: string;
    gis_note: string;
  };
  tcs_types: string[];
  segments: Segment[];
  assets: Asset[];
}

export const DigitalTwin: React.FC<{ onOpenDocument: (docId: number, page?: number) => void; initialSearch?: string }> = ({
  onOpenDocument,
  initialSearch = '',
}) => {
  const [data, setData] = useState<CorridorResponse | null>(null);
  const [search, setSearch] = useState(initialSearch);
  const [tcsFilter, setTcsFilter] = useState('All');
  const [selectedSeg, setSelectedSeg] = useState<Segment | null>(null);
  const [segDetail, setSegDetail] = useState<{ assets: Asset[]; inspections: any[]; related_findings: any[] } | null>(null);
  const [zoom, setZoom] = useState(1);

  const load = () => {
    const params = new URLSearchParams();
    if (search.trim()) params.set('q', search.trim());
    if (tcsFilter !== 'All') params.set('tcs_type', tcsFilter);
    apiGet<CorridorResponse>(`/api/chainages?${params.toString()}`).then((res) => {
      setData(res);
      if (res.segments.length > 0 && !selectedSeg) {
        setSelectedSeg(res.segments[0]);
      }
    });
  };

  useEffect(() => {
    load();
  }, [tcsFilter]);

  useEffect(() => {
    if (selectedSeg) {
      apiGet<{ assets: Asset[]; inspections: any[]; related_findings: any[] }>(`/api/chainages/${selectedSeg.id}`)
        .then(setSegDetail)
        .catch(() => setSegDetail(null));
    }
  }, [selectedSeg?.id]);

  const totalSpanM = data ? data.corridor.end_chainage_m - data.corridor.start_chainage_m : 56230;

  return (
    <div className="space-y-5">
      <div className="flex flex-col gap-3 rounded-lg border border-slate-800 bg-[#111827] p-4 lg:flex-row lg:items-center lg:justify-between">
        <div>
          <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-blue-400">
            <Compass className="h-4 w-4" /> Highway Digital Twin — Schematic Linear Corridor
          </div>
          <p className="mt-1 text-xs text-slate-400">
            {data?.corridor.gis_note || 'Schematic linear corridor representation for NH-753B (Ch. 116+670 to 172+900, 56.230 km).'}
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <div className="relative">
            <Search className="absolute left-2.5 top-2 h-3.5 w-3.5 text-slate-400" />
            <input
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              onKeyDown={(e) => e.key === 'Enter' && load()}
              placeholder="Search chainage (e.g. 120+620)..."
              className="rounded border border-slate-700 bg-[#0B0F17] py-1.5 pl-8 pr-3 font-mono text-xs text-slate-100 focus:border-blue-500 focus:outline-none"
            />
          </div>
          <select
            value={tcsFilter}
            onChange={(e) => setTcsFilter(e.target.value)}
            className="rounded border border-slate-700 bg-[#0B0F17] px-2.5 py-1.5 text-xs text-slate-200"
          >
            <option value="All">All TCS Types</option>
            {data?.tcs_types.map((t) => (
              <option key={t} value={t}>{t}</option>
            ))}
          </select>
          <button onClick={load} className="rounded bg-blue-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-blue-500">
            Locate
          </button>
          <div className="flex items-center gap-1 rounded border border-slate-700 bg-[#0B0F17] px-1.5 py-1">
            <button onClick={() => setZoom((z) => Math.max(1, z - 0.5))} className="p-0.5 text-slate-300 hover:text-white">
              <ZoomOut className="h-3.5 w-3.5" />
            </button>
            <span className="font-mono text-[11px] text-slate-400">{zoom.toFixed(1)}x</span>
            <button onClick={() => setZoom((z) => Math.min(4, z + 0.5))} className="p-0.5 text-slate-300 hover:text-white">
              <ZoomIn className="h-3.5 w-3.5" />
            </button>
          </div>
        </div>
      </div>

      {/* Schematic Linear Corridor Canvas */}
      <div className="rounded-lg border border-slate-800 bg-[#111827] p-4">
        <div className="mb-3 flex items-center justify-between text-xs text-slate-400">
          <span className="font-mono">START: {data?.corridor.start_chainage || '116+670'}</span>
          <span className="rounded border border-slate-700 bg-slate-900 px-2 py-0.5 text-[11px] text-slate-300">
            Extracted TCS Intervals: {data?.segments.length ?? 0} / {data?.corridor.expected_tcs_intervals ?? 126} • Assets: {data?.assets.length ?? 0}
          </span>
          <span className="font-mono">END: {data?.corridor.end_chainage || '172+900'}</span>
        </div>

        <div className="overflow-x-auto pb-2">
          <div style={{ width: `${zoom * 100}%`, minWidth: '100%' }} className="relative rounded border border-slate-800 bg-[#0B0F17] p-4">
            {/* Base Alignment Axis */}
            <div className="relative h-14 w-full rounded bg-slate-900/90 border border-slate-800 flex items-center">
              <div className="absolute inset-x-0 top-1/2 h-0.5 -translate-y-1/2 bg-slate-700" />
              {data && data.segments.length === 0 ? (
                <div className="z-10 mx-auto flex items-center gap-2 rounded bg-slate-900/95 px-3 py-1.5 text-xs text-amber-300 border border-amber-500/30">
                  <Info className="h-4 w-4" />
                  No TCS intervals extracted yet. Ingest the NH-753B TCS PDF/schedule in Document Intelligence to populate all 126 intervals.
                </div>
              ) : (
                data?.segments.map((seg) => {
                  const leftPct = Math.max(0, ((seg.start_chainage_m - data.corridor.start_chainage_m) / totalSpanM) * 100);
                  const widthPct = Math.max(0.6, (seg.length_m / totalSpanM) * 100);
                  const isSel = selectedSeg?.id === seg.id;
                  return (
                    <button
                      key={seg.id}
                      onClick={() => setSelectedSeg(seg)}
                      title={`${seg.tcs_id}: ${seg.start_chainage} – ${seg.end_chainage}`}
                      style={{ left: `${leftPct}%`, width: `${widthPct}%` }}
                      className={`absolute top-2 bottom-2 rounded-sm border transition ${
                        isSel
                          ? 'z-20 border-amber-400 bg-blue-500/70 ring-2 ring-amber-400/40'
                          : 'border-blue-500/40 bg-blue-600/35 hover:bg-blue-500/55'
                      }`}
                    />
                  );
                })
              )}

              {/* Asset Pins */}
              {data?.assets.map((a) => {
                if (a.chainage_m === null) return null;
                const leftPct = Math.max(0, Math.min(99, ((a.chainage_m - data.corridor.start_chainage_m) / totalSpanM) * 100));
                return (
                  <div
                    key={a.id}
                    style={{ left: `${leftPct}%` }}
                    title={`${a.asset_type} @ ${a.chainage}: ${a.asset_name}`}
                    className="absolute -top-1.5 h-3 w-3 -translate-x-1/2 rotate-45 border border-emerald-300 bg-emerald-500"
                  />
                );
              })}
            </div>

            {/* Km Ruler */}
            <div className="mt-2 flex justify-between font-mono text-[10px] text-slate-500">
              <span>116+670</span>
              <span>128+000</span>
              <span>140+000</span>
              <span>152+000</span>
              <span>164+000</span>
              <span>172+900</span>
            </div>
          </div>
        </div>
      </div>

      {/* Segment List + Inspector */}
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
        <div className="rounded-lg border border-slate-800 bg-[#111827] p-4">
          <h3 className="mb-3 flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-slate-300">
            <Layers className="h-4 w-4 text-blue-400" /> Chainage Intervals ({data?.segments.length ?? 0})
          </h3>
          <div className="max-h-96 space-y-1.5 overflow-y-auto pr-1">
            {data?.segments.length === 0 && (
              <div className="text-xs text-slate-400">No TCS intervals available in database.</div>
            )}
            {data?.segments.map((s) => (
              <button
                key={s.id}
                onClick={() => setSelectedSeg(s)}
                className={`flex w-full items-center justify-between rounded border px-3 py-2 text-left text-xs transition ${
                  selectedSeg?.id === s.id
                    ? 'border-blue-500 bg-blue-600/15 text-slate-100'
                    : 'border-slate-800 bg-[#0B0F17] text-slate-300 hover:border-slate-700'
                }`}
              >
                <div>
                  <span className="font-mono font-semibold text-blue-400">{s.tcs_id}</span>
                  <div className="font-mono text-[11px] text-slate-400">{s.start_chainage} → {s.end_chainage}</div>
                </div>
                <span className="font-mono text-[11px] text-slate-400">{s.length_m} m</span>
              </button>
            ))}
          </div>
        </div>

        <div className="lg:col-span-2 rounded-lg border border-slate-800 bg-[#111827] p-5">
          {selectedSeg ? (
            <div className="space-y-4">
              <div className="flex items-start justify-between border-b border-slate-800 pb-3">
                <div>
                  <div className="font-mono text-xs text-blue-400">TCS INTERVAL #{selectedSeg.sequence_no}</div>
                  <h3 className="text-lg font-bold text-slate-100">
                    {selectedSeg.tcs_id} • Ch. {selectedSeg.start_chainage} to {selectedSeg.end_chainage}
                  </h3>
                </div>
                {selectedSeg.source_document_id && (
                  <button
                    onClick={() => onOpenDocument(selectedSeg.source_document_id!, selectedSeg.source_page || 1)}
                    className="flex items-center gap-1.5 rounded border border-slate-700 bg-slate-800 px-3 py-1.5 text-xs text-slate-200 hover:bg-slate-700"
                  >
                    <FileText className="h-3.5 w-3.5" /> View Source (p.{selectedSeg.source_page || 1})
                  </button>
                )}
              </div>

              <div className="grid grid-cols-2 gap-3 sm:grid-cols-3">
                <div className="rounded border border-slate-800 bg-[#0B0F17] p-3">
                  <div className="text-[11px] text-slate-400">Interval Length</div>
                  <div className="mt-1 font-mono text-sm font-semibold text-slate-100">{selectedSeg.length_m} m</div>
                </div>
                <div className="rounded border border-slate-800 bg-[#0B0F17] p-3">
                  <div className="text-[11px] text-slate-400">Carriageway</div>
                  <div className="mt-1 text-xs text-slate-200">{selectedSeg.carriageway_config || 'As per TCS drawing'}</div>
                </div>
                <div className="rounded border border-slate-800 bg-[#0B0F17] p-3">
                  <div className="text-[11px] text-slate-400">Median / Shoulders</div>
                  <div className="mt-1 text-xs text-slate-200">{selectedSeg.median_info || selectedSeg.shoulder_info || 'Not explicitly parsed'}</div>
                </div>
              </div>

              {segDetail && (
                <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                  <div className="rounded border border-slate-800 bg-[#0B0F17] p-3">
                    <div className="text-xs font-semibold text-slate-300">Associated Structures & Furniture ({segDetail.assets.length})</div>
                    <ul className="mt-2 space-y-1 text-xs text-slate-400">
                      {segDetail.assets.length === 0 ? <li>None linked in this interval.</li> : segDetail.assets.map((a) => (
                        <li key={a.id}>• <span className="text-emerald-400">{a.asset_type}</span> @ {a.chainage}: {a.asset_name}</li>
                      ))}
                    </ul>
                  </div>
                  <div className="rounded border border-slate-800 bg-[#0B0F17] p-3">
                    <div className="text-xs font-semibold text-slate-300">AI-MC Inspections & Findings</div>
                    <ul className="mt-2 space-y-1 text-xs text-slate-400">
                      {segDetail.inspections.length === 0 && segDetail.related_findings.length === 0 ? (
                        <li>No interval-specific alerts recorded.</li>
                      ) : (
                        <>
                          {segDetail.inspections.map((i) => <li key={`i-${i.id}`}>• [Inspection] {i.issue_title}</li>)}
                          {segDetail.related_findings.map((f) => <li key={`f-${f.id}`}>• [{f.finding_code}] {f.title}</li>)}
                        </>
                      )}
                    </ul>
                  </div>
                </div>
              )}
            </div>
          ) : (
            <div className="py-12 text-center text-xs text-slate-400">
              Select a chainage interval on the corridor schematic or list to inspect its engineering configuration and linked assets.
            </div>
          )}
        </div>
      </div>
    </div>
  );
};
