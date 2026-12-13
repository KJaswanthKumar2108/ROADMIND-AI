import React, { useEffect, useState } from 'react';
import { Activity, AlertTriangle, Camera, PlusCircle, Upload } from 'lucide-react';
import { apiGet, apiPatch, apiPost } from '../api';

export const ConstructionView: React.FC = () => {
  const [records, setRecords] = useState<any[]>([]);
  const [inspections, setInspections] = useState<any[]>([]);
  const [thresholds, setThresholds] = useState({ minComp: 98.0, maxGrad: 8.0, minTemp: 120.0, maxTemp: 165.0 });
  const [form, setForm] = useState({ chainage: '126+400', equipment_id: 'PAVER-AI-03', layer_name: 'DBM', surface_grading_mm: '9.5', compaction_pct: '96.0', temperature_c: '138' });
  const [photoResult, setPhotoResult] = useState<any>(null);
  const [msg, setMsg] = useState<string | null>(null);

  const load = () => {
    apiGet<{ records: any[]; inspections: any[] }>('/api/construction/records').then((r) => {
      setRecords(r.records);
      setInspections(r.inspections);
    });
  };

  useEffect(() => {
    load();
  }, []);

  const submitTelemetry = async (e: React.FormEvent) => {
    e.preventDefault();
    setMsg(null);
    try {
      const res = await apiPost<any>('/api/construction/records', {
        chainage: form.chainage,
        equipment_id: form.equipment_id,
        layer_name: form.layer_name,
        surface_grading_mm: parseFloat(form.surface_grading_mm),
        compaction_pct: parseFloat(form.compaction_pct),
        temperature_c: parseFloat(form.temperature_c),
        is_simulated: true,
        min_compaction_pct: thresholds.minComp,
        max_grading_mm: thresholds.maxGrad,
        min_temp_c: thresholds.minTemp,
        max_temp_c: thresholds.maxTemp,
      });
      setMsg(
        res.inspection_generated
          ? `Recorded telemetry at ${form.chainage}. Deviation detected — inspection alert generated!`
          : `Recorded telemetry at ${form.chainage}. Within configured demo thresholds.`
      );
      load();
    } catch (err: any) {
      setMsg(`Error: ${err.message}`);
    }
  };

  const uploadCsv = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    const fd = new FormData();
    fd.append('file', file);
    const res = await apiPost<any>('/api/construction/upload-csv', fd);
    setMsg(`CSV ingested: ${res.inserted} record(s), ${res.deviations_flagged} deviation(s) flagged.`);
    load();
    e.target.value = '';
  };

  const analyzePhoto = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    const fd = new FormData();
    fd.append('file', file);
    fd.append('chainage', form.chainage);
    try {
      const res = await apiPost<any>('/api/construction/analyze-image', fd);
      setPhotoResult(res);
    } catch (err: any) {
      setPhotoResult({ error: err.message });
    }
    e.target.value = '';
  };

  const updateInspection = async (id: number, status: string) => {
    await apiPatch(`/api/construction/inspections/${id}?status=${encodeURIComponent(status)}`);
    load();
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-amber-500/35 bg-amber-500/10 px-4 py-3">
        <div className="flex items-center gap-2 text-xs text-amber-200">
          <AlertTriangle className="h-4 w-4 shrink-0 text-amber-400" />
          <span>
            <strong>SIMULATED DEMO DATA & ILLUSTRATIVE THRESHOLDS:</strong> Supports Schedule B AI-MC demonstration. Thresholds below are user-configurable demo values until official approved NHAI specifications are entered.
          </span>
        </div>
        <label className="flex cursor-pointer items-center gap-1.5 rounded border border-slate-700 bg-slate-900 px-3 py-1.5 text-xs text-slate-200 hover:bg-slate-800">
          <Upload className="h-3.5 w-3.5" /> Upload Telemetry CSV
          <input type="file" accept=".csv" className="hidden" onChange={uploadCsv} />
        </label>
      </div>

      {msg && <div className="rounded border border-blue-500/30 bg-blue-500/10 px-4 py-2 text-xs text-blue-200">{msg}</div>}

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
        {/* Manual Telemetry + Configurable Thresholds */}
        <form onSubmit={submitTelemetry} className="rounded-lg border border-slate-800 bg-[#111827] p-4 space-y-3">
          <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-blue-400">
            <PlusCircle className="h-4 w-4" /> Record AI-MC Telemetry (Demo)
          </div>
          <div className="grid grid-cols-2 gap-2 text-xs">
            <label className="space-y-1">
              <span className="text-slate-400">Chainage</span>
              <input value={form.chainage} onChange={(e) => setForm({ ...form, chainage: e.target.value })} className="w-full rounded border border-slate-700 bg-[#0B0F17] px-2.5 py-1.5 font-mono text-slate-100" />
            </label>
            <label className="space-y-1">
              <span className="text-slate-400">Equipment ID</span>
              <input value={form.equipment_id} onChange={(e) => setForm({ ...form, equipment_id: e.target.value })} className="w-full rounded border border-slate-700 bg-[#0B0F17] px-2.5 py-1.5 font-mono text-slate-100" />
            </label>
            <label className="space-y-1">
              <span className="text-slate-400">Layer</span>
              <input value={form.layer_name} onChange={(e) => setForm({ ...form, layer_name: e.target.value })} className="w-full rounded border border-slate-700 bg-[#0B0F17] px-2.5 py-1.5 text-slate-100" />
            </label>
            <label className="space-y-1">
              <span className="text-slate-400">Compaction (%)</span>
              <input type="number" step="0.1" value={form.compaction_pct} onChange={(e) => setForm({ ...form, compaction_pct: e.target.value })} className="w-full rounded border border-slate-700 bg-[#0B0F17] px-2.5 py-1.5 font-mono text-slate-100" />
            </label>
            <label className="space-y-1">
              <span className="text-slate-400">Grading Dev (mm)</span>
              <input type="number" step="0.1" value={form.surface_grading_mm} onChange={(e) => setForm({ ...form, surface_grading_mm: e.target.value })} className="w-full rounded border border-slate-700 bg-[#0B0F17] px-2.5 py-1.5 font-mono text-slate-100" />
            </label>
            <label className="space-y-1">
              <span className="text-slate-400">Temp (°C)</span>
              <input type="number" step="0.5" value={form.temperature_c} onChange={(e) => setForm({ ...form, temperature_c: e.target.value })} className="w-full rounded border border-slate-700 bg-[#0B0F17] px-2.5 py-1.5 font-mono text-slate-100" />
            </label>
          </div>
          <div className="border-t border-slate-800 pt-2 text-[11px] text-slate-400">
            Illustrative Demo Thresholds: Min Compaction <span className="font-mono text-slate-200">{thresholds.minComp}%</span> | Max Grading <span className="font-mono text-slate-200">{thresholds.maxGrad}mm</span>
            <div className="mt-1.5 grid grid-cols-2 gap-2">
              <input type="number" step="0.5" value={thresholds.minComp} onChange={(e) => setThresholds({ ...thresholds, minComp: parseFloat(e.target.value) || 98 })} className="rounded border border-slate-700 bg-[#0B0F17] px-2 py-1 font-mono text-xs text-slate-200" />
              <input type="number" step="0.5" value={thresholds.maxGrad} onChange={(e) => setThresholds({ ...thresholds, maxGrad: parseFloat(e.target.value) || 8 })} className="rounded border border-slate-700 bg-[#0B0F17] px-2 py-1 font-mono text-xs text-slate-200" />
            </div>
          </div>
          <button type="submit" className="w-full rounded bg-blue-600 py-2 text-xs font-semibold text-white hover:bg-blue-500">
            Submit & Evaluate Thresholds
          </button>
        </form>

        {/* AI Visual Site Photo Inspection */}
        <div className="rounded-lg border border-slate-800 bg-[#111827] p-4 space-y-3">
          <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-emerald-400">
            <Camera className="h-4 w-4" /> AI-Assisted Site Photo Inspection
          </div>
          <p className="text-xs text-slate-400">
            Upload a pavement or site photograph to identify visible surface observations (cracks, potholes, unevenness). Visual observations do not certify pavement quality.
          </p>
          <label className="flex cursor-pointer items-center justify-center gap-2 rounded border border-dashed border-slate-700 bg-[#0B0F17] py-6 text-xs text-slate-300 hover:border-blue-500">
            <Camera className="h-4 w-4 text-blue-400" /> Select Site Image (PNG / JPG)
            <input type="file" accept=".png,.jpg,.jpeg,.webp" className="hidden" onChange={analyzePhoto} />
          </label>
          {photoResult && (
            <div className="rounded border border-slate-800 bg-[#0B0F17] p-3 text-xs space-y-1.5">
              {photoResult.error ? (
                <div className="text-red-400">{photoResult.error}</div>
              ) : (
                <>
                  <div className="font-mono text-[10px] text-blue-400">{photoResult.provider}</div>
                  <div className="text-slate-200">{photoResult.visible_observations}</div>
                  <div className="text-[11px] text-amber-300">{photoResult.disclaimer}</div>
                </>
              )}
            </div>
          )}
        </div>

        {/* Inspection Alerts */}
        <div className="rounded-lg border border-slate-800 bg-[#111827] p-4 space-y-3">
          <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-red-400">
            <Activity className="h-4 w-4" /> Generated Inspection Alerts ({inspections.length})
          </div>
          <div className="max-h-72 space-y-2 overflow-y-auto pr-1">
            {inspections.map((i) => (
              <div key={i.id} className="rounded border border-slate-800 bg-[#0B0F17] p-3 text-xs">
                <div className="flex items-center justify-between">
                  <span className="font-mono font-semibold text-amber-300">Ch. {i.chainage}</span>
                  <select
                    value={i.status}
                    onChange={(e) => updateInspection(i.id, e.target.value)}
                    className="rounded border border-slate-700 bg-slate-900 px-1.5 py-0.5 text-[11px] text-slate-200"
                  >
                    <option value="Open">Open</option>
                    <option value="Under Review">Under Review</option>
                    <option value="Approved">Approved</option>
                    <option value="Rework Required">Rework Required</option>
                  </select>
                </div>
                <div className="mt-1 font-medium text-slate-200">{i.issue_title}</div>
                <div className="mt-0.5 text-[11px] text-slate-400">{i.observations}</div>
              </div>
            ))}
          </div>
        </div>
      </div>

      {/* Telemetry Table */}
      <div className="overflow-x-auto rounded-lg border border-slate-800 bg-[#111827]">
        <table className="w-full text-left text-xs">
          <thead className="border-b border-slate-800 bg-slate-900/70 text-slate-400">
            <tr>
              <th className="px-4 py-2.5">Provenance</th>
              <th className="px-4 py-2.5">Chainage</th>
              <th className="px-4 py-2.5">Equipment</th>
              <th className="px-4 py-2.5">Layer</th>
              <th className="px-4 py-2.5">Compaction %</th>
              <th className="px-4 py-2.5">Grading (mm)</th>
              <th className="px-4 py-2.5">Status</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-800/80">
            {records.map((r) => (
              <tr key={r.id} className="hover:bg-slate-800/30">
                <td className="px-4 py-2.5">
                  <span className="rounded bg-amber-500/15 px-1.5 py-0.5 text-[10px] font-semibold text-amber-300">{r.data_label}</span>
                </td>
                <td className="px-4 py-2.5 font-mono text-slate-200">{r.chainage}</td>
                <td className="px-4 py-2.5 font-mono text-slate-300">{r.equipment_id}</td>
                <td className="px-4 py-2.5 text-slate-300">{r.layer_name}</td>
                <td className="px-4 py-2.5 font-mono text-slate-200">{r.compaction_pct ?? '-'}</td>
                <td className="px-4 py-2.5 font-mono text-slate-200">{r.surface_grading_mm ?? '-'}</td>
                <td className="px-4 py-2.5">
                  {r.deviation_detected ? (
                    <span className="rounded bg-red-500/15 px-2 py-0.5 text-[10px] font-semibold text-red-300">DEVIATION</span>
                  ) : (
                    <span className="rounded bg-emerald-500/15 px-2 py-0.5 text-[10px] font-semibold text-emerald-300">WITHIN DEMO BAND</span>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
};
