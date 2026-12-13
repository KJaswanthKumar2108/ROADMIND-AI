import React from 'react';
import {
  AlertTriangle,
  ArrowRight,
  CheckCircle2,
  FileWarning,
  Layers,
  MapPin,
  Play,
  ShieldAlert,
  Sparkles,
} from 'lucide-react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { DashboardData, NavModuleId } from '../types';

interface Props {
  data: DashboardData;
  onNavigate: (module: NavModuleId) => void;
  onTriggerIngest: () => void;
  ingesting: boolean;
}

const PROVENANCE_BADGE: Record<string, { label: string; cls: string }> = {
  source_context: { label: 'SOURCE CONTEXT', cls: 'bg-blue-500/15 text-blue-300 border-blue-500/30' },
  extracted: { label: 'EXTRACTED', cls: 'bg-emerald-500/15 text-emerald-300 border-emerald-500/30' },
  calculated: { label: 'CALCULATED', cls: 'bg-cyan-500/15 text-cyan-300 border-cyan-500/30' },
  simulated_demo: { label: 'SIMULATED DEMO', cls: 'bg-amber-500/15 text-amber-300 border-amber-500/30' },
  unavailable: { label: 'UNAVAILABLE', cls: 'bg-slate-700/60 text-slate-400 border-slate-600' },
};

const SEV_COLORS: Record<string, string> = {
  Critical: '#EF4444',
  High: '#F97316',
  Medium: '#F59E0B',
  Low: '#3B82F6',
  Informational: '#64748B',
};

export const CommandCenter: React.FC<Props> = ({ data, onNavigate, onTriggerIngest, ingesting }) => {
  const { project, source_resources, metrics, findings_by_severity, chainage_coverage, construction_progress_series, critical_findings } = data;
  const missingSources = source_resources.filter((s) => s.status === 'missing');

  const sevData = Object.entries(findings_by_severity)
    .filter(([, v]) => v > 0)
    .map(([name, value]) => ({ name, value, color: SEV_COLORS[name] || '#64748B' }));

  const kpis: Array<{
    title: string;
    value: string | number;
    sub: string;
    prov: string;
    target: NavModuleId;
  }> = [
    {
      title: 'Design Corridor Length',
      value: `${project.design_length_km.toFixed(3)} km`,
      sub: `Ch. ${project.start_chainage} to ${project.end_chainage}`,
      prov: metrics.design_length_km.provenance,
      target: 'digital-twin',
    },
    {
      title: 'TCS Intervals Extracted',
      value: `${metrics.tcs_intervals_extracted.value ?? 0} / ${project.expected_tcs_intervals}`,
      sub: 'Expected in TCS schedule',
      prov: metrics.tcs_intervals_extracted.provenance,
      target: 'digital-twin',
    },
    {
      title: 'Documents Indexed',
      value: metrics.documents_indexed.value ?? 0,
      sub: `${metrics.engineering_assets.value ?? 0} engineering assets parsed`,
      prov: metrics.documents_indexed.provenance,
      target: 'documents',
    },
    {
      title: 'Pending Audit Findings',
      value: metrics.pending_findings.value ?? 0,
      sub: `${metrics.pending_findings.total ?? 0} total audit candidates`,
      prov: metrics.pending_findings.provenance,
      target: 'audit',
    },
    {
      title: 'AI-MC Telemetry Records',
      value: metrics.construction_records.value ?? 0,
      sub: `${metrics.open_inspection_alerts.value ?? 0} open inspection alert(s)`,
      prov: metrics.construction_records.provenance,
      target: 'construction',
    },
    {
      title: 'Cost & Env Review Items',
      value: `${metrics.cost_findings.value ?? 0} / ${metrics.environmental_items.value ?? 0}`,
      sub: 'Cost findings / Env obligations',
      prov: (metrics.cost_findings.value || 0) > 0 ? 'extracted' : 'unavailable',
      target: 'cost',
    },
  ];

  const demos: Array<{ num: string; title: string; desc: string; target: NavModuleId }> = [
    { num: 'DEMO 1', title: 'Project Intelligence', desc: 'NH-753B corridor, length & source inventory', target: 'documents' },
    { num: 'DEMO 2', title: 'Engineering Audit', desc: 'Cross-doc discrepancies & evidence review', target: 'audit' },
    { num: 'DEMO 3', title: 'Chainage Digital Twin', desc: 'Interactive 56.230 km linear corridor', target: 'digital-twin' },
    { num: 'DEMO 4', title: 'AI-MC Monitoring', desc: 'Simulated telemetry & deviation alerts', target: 'construction' },
    { num: 'DEMO 5', title: 'Cost Assurance', desc: 'Excel formula & arithmetic verification', target: 'cost' },
  ];

  return (
    <div className="space-y-6">
      {/* Header Banner */}
      <div className="flex flex-col gap-4 rounded-lg border border-slate-800 bg-[#111827] p-5 lg:flex-row lg:items-center lg:justify-between">
        <div>
          <div className="flex items-center gap-2 text-xs font-medium uppercase tracking-wider text-blue-400">
            <MapPin className="h-3.5 w-3.5" /> {project.highway_number} • {project.state}
          </div>
          <h1 className="mt-1 text-xl font-bold text-slate-100">{project.name}</h1>
          <p className="mt-1 text-xs text-slate-400">
            {project.scope} • Schedule A Existing Length: <span className="font-mono text-slate-200">{project.schedule_a_existing_length_km} km</span> vs Design Length: <span className="font-mono text-slate-200">{project.design_length_km.toFixed(3)} km</span>
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2.5">
          <button
            onClick={onTriggerIngest}
            disabled={ingesting}
            className="flex items-center gap-2 rounded-md border border-blue-500/40 bg-blue-600/20 px-3.5 py-2 text-xs font-semibold text-blue-300 hover:bg-blue-600/30 disabled:opacity-50"
          >
            <Layers className="h-3.5 w-3.5" />
            {ingesting ? 'Scanning & Ingesting...' : 'Scan & Ingest NHAI Sources'}
          </button>
          <button
            onClick={() => onNavigate('copilot')}
            className="flex items-center gap-2 rounded-md bg-blue-600 px-3.5 py-2 text-xs font-semibold text-white hover:bg-blue-500"
          >
            <Sparkles className="h-3.5 w-3.5" /> Ask Engineering Copilot
          </button>
        </div>
      </div>

      {/* Missing Source Alert if data/nhai-source is incomplete */}
      {missingSources.length > 0 && (
        <div className="rounded-lg border border-amber-500/35 bg-amber-500/10 p-4">
          <div className="flex items-start gap-3">
            <FileWarning className="mt-0.5 h-5 w-5 shrink-0 text-amber-400" />
            <div className="flex-1">
              <h3 className="text-xs font-semibold uppercase tracking-wider text-amber-300">
                Missing NHAI Source Files Detected ({missingSources.length} of {source_resources.length})
              </h3>
              <p className="mt-1 text-xs text-amber-200/80">
                The following expected NH-753B source resources are not currently present in <code className="rounded bg-black/30 px-1 py-0.5 font-mono">data/nhai-source/</code>. ROADMIND AI will never fabricate extracted content; place the archives/PDFs in <code className="rounded bg-black/30 px-1 py-0.5 font-mono">data/nhai-source/</code> or upload them in Document Intelligence.
              </p>
              <div className="mt-2 flex flex-wrap gap-1.5">
                {missingSources.map((s) => (
                  <span key={s.id} className="rounded border border-amber-500/30 bg-black/30 px-2 py-0.5 font-mono text-[11px] text-amber-200">
                    {s.expected_name}
                  </span>
                ))}
              </div>
            </div>
          </div>
        </div>
      )}

      {/* KPI Grid */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-3">
        {kpis.map((k) => {
          const badge = PROVENANCE_BADGE[k.prov] || PROVENANCE_BADGE.unavailable;
          return (
            <button
              key={k.title}
              onClick={() => onNavigate(k.target)}
              className="group flex flex-col justify-between rounded-lg border border-slate-800 bg-[#111827] p-4 text-left transition hover:border-blue-500/50 hover:bg-[#151F32]"
            >
              <div className="flex w-full items-center justify-between">
                <span className="text-xs font-medium text-slate-400">{k.title}</span>
                <span className={`rounded border px-1.5 py-0.5 text-[10px] font-semibold tracking-wide ${badge.cls}`}>
                  {badge.label}
                </span>
              </div>
              <div className="mt-2.5 flex items-baseline justify-between">
                <span className="font-mono text-2xl font-bold text-slate-100">{k.value}</span>
                <ArrowRight className="h-4 w-4 text-slate-600 transition group-hover:translate-x-0.5 group-hover:text-blue-400" />
              </div>
              <div className="mt-1 text-xs text-slate-400">{k.sub}</div>
            </button>
          );
        })}
      </div>

      {/* Guided Hackathon Demo Mode */}
      <div className="rounded-lg border border-slate-800 bg-[#111827] p-4">
        <div className="mb-3 flex items-center justify-between">
          <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-slate-300">
            <Play className="h-3.5 w-3.5 text-emerald-400" /> Guided Demonstration Mode (30-Second Judge Walkthrough)
          </div>
          <span className="text-[11px] text-slate-400">Click any scenario to launch live module</span>
        </div>
        <div className="grid grid-cols-1 gap-2.5 md:grid-cols-5">
          {demos.map((d) => (
            <button
              key={d.num}
              onClick={() => onNavigate(d.target)}
              className="rounded border border-slate-800 bg-[#0B0F17] p-3 text-left transition hover:border-emerald-500/40 hover:bg-slate-900"
            >
              <div className="font-mono text-[10px] font-bold text-emerald-400">{d.num}</div>
              <div className="mt-1 text-xs font-semibold text-slate-100">{d.title}</div>
              <div className="mt-0.5 text-[11px] text-slate-400">{d.desc}</div>
            </button>
          ))}
        </div>
      </div>

      {/* Charts Row */}
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
        <div className="lg:col-span-2 rounded-lg border border-slate-800 bg-[#111827] p-4">
          <div className="mb-3 flex items-center justify-between">
            <h2 className="text-sm font-semibold text-slate-100">Corridor Chainage Coverage (Ch. 116+670 – 172+900)</h2>
            <span className="text-[11px] text-slate-400">5 km buckets</span>
          </div>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={chainage_coverage}>
                <CartesianGrid strokeDasharray="3 3" stroke="#1F2937" />
                <XAxis dataKey="bucket" tick={{ fill: '#94A3B8', fontSize: 11 }} />
                <YAxis tick={{ fill: '#94A3B8', fontSize: 11 }} />
                <Tooltip contentStyle={{ backgroundColor: '#0F172A', borderColor: '#334155', fontSize: 12 }} />
                <Bar dataKey="tcs_segments" name="TCS Intervals" fill="#3B82F6" radius={[3, 3, 0, 0]} />
                <Bar dataKey="assets" name="Assets" fill="#10B981" radius={[3, 3, 0, 0]} />
                <Bar dataKey="telemetry_points" name="Demo Telemetry" fill="#F59E0B" radius={[3, 3, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="rounded-lg border border-slate-800 bg-[#111827] p-4">
          <h2 className="mb-3 text-sm font-semibold text-slate-100">Engineering Findings by Severity</h2>
          <div className="h-52">
            <ResponsiveContainer width="100%" height="100%">
              <PieChart>
                <Pie data={sevData} dataKey="value" nameKey="name" innerRadius={48} outerRadius={78} paddingAngle={3}>
                  {sevData.map((entry, idx) => (
                    <Cell key={idx} fill={entry.color} />
                  ))}
                </Pie>
                <Tooltip contentStyle={{ backgroundColor: '#0F172A', borderColor: '#334155', fontSize: 12 }} />
              </PieChart>
            </ResponsiveContainer>
          </div>
          <div className="mt-2 flex flex-wrap justify-center gap-3 text-xs">
            {sevData.map((s) => (
              <div key={s.name} className="flex items-center gap-1.5 text-slate-300">
                <span className="h-2.5 w-2.5 rounded-full" style={{ backgroundColor: s.color }} />
                <span>{s.name}: {s.value}</span>
              </div>
            ))}
          </div>
        </div>
      </div>

      {/* Bottom Row: Construction Progress (Simulated Demo) + Critical Findings */}
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        <div className="rounded-lg border border-slate-800 bg-[#111827] p-4">
          <div className="mb-3 flex items-center justify-between">
            <h2 className="text-sm font-semibold text-slate-100">AI-MC Compaction & Progress</h2>
            <span className="rounded border border-amber-500/30 bg-amber-500/10 px-2 py-0.5 text-[10px] font-semibold text-amber-300">
              SIMULATED DEMO DATA
            </span>
          </div>
          <div className="h-56">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={construction_progress_series}>
                <CartesianGrid strokeDasharray="3 3" stroke="#1F2937" />
                <XAxis dataKey="chainage" tick={{ fill: '#94A3B8', fontSize: 11 }} />
                <YAxis domain={[90, 100]} tick={{ fill: '#94A3B8', fontSize: 11 }} />
                <Tooltip contentStyle={{ backgroundColor: '#0F172A', borderColor: '#334155', fontSize: 12 }} />
                <Bar dataKey="compaction_pct" name="Compaction %" fill="#10B981" radius={[3, 3, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="rounded-lg border border-slate-800 bg-[#111827] p-4">
          <div className="mb-3 flex items-center justify-between">
            <h2 className="flex items-center gap-2 text-sm font-semibold text-slate-100">
              <ShieldAlert className="h-4 w-4 text-red-400" /> Critical & High Priority Audit Items
            </h2>
            <button onClick={() => onNavigate('audit')} className="text-xs font-medium text-blue-400 hover:underline">
              Open Audit Engine
            </button>
          </div>
          <div className="space-y-2.5">
            {critical_findings.length === 0 ? (
              <div className="flex items-center gap-2 text-xs text-slate-400">
                <CheckCircle2 className="h-4 w-4 text-emerald-400" /> No critical/high findings open.
              </div>
            ) : (
              critical_findings.map((f) => (
                <button
                  key={f.id}
                  onClick={() => onNavigate('audit')}
                  className="flex w-full items-start justify-between rounded border border-slate-800 bg-[#0B0F17] p-3 text-left hover:border-slate-700"
                >
                  <div>
                    <div className="flex items-center gap-2">
                      <span className="font-mono text-xs font-bold text-blue-400">{f.finding_code}</span>
                      <span className="rounded bg-red-500/15 px-1.5 py-0.5 text-[10px] font-semibold text-red-300">{f.severity}</span>
                      <span className="text-[11px] text-slate-400">{f.relevant_chainage || 'Corridor-wide'}</span>
                    </div>
                    <div className="mt-1 text-xs font-medium text-slate-200">{f.title}</div>
                  </div>
                  <AlertTriangle className="h-4 w-4 shrink-0 text-amber-400" />
                </button>
              ))
            )}
          </div>
        </div>
      </div>
    </div>
  );
};
