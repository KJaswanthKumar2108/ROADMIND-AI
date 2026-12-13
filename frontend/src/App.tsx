import React, { useEffect, useState } from 'react';
import {
  Activity,
  Bot,
  Calculator,
  Compass,
  FileSearch,
  FileText,
  LayoutDashboard,
  Leaf,
  Search,
  Settings,
  ShieldAlert,
  TrendingUp,
} from 'lucide-react';
import { apiGet, apiPost } from './api';
import { DashboardData, NavModuleId } from './types';
import { BrandLogo } from './components/BrandLogo';
import { CommandCenter } from './components/CommandCenter';
import { DigitalTwin } from './components/DigitalTwin';
import { CopilotView } from './components/CopilotView';
import { DocumentsView } from './components/DocumentsView';
import { AuditView } from './components/AuditView';
import { ConstructionView } from './components/ConstructionView';
import { RiskView } from './components/RiskView';
import { CostView } from './components/CostView';
import { EnvironmentView } from './components/EnvironmentView';
import { ReportsView } from './components/ReportsView';
import { SettingsView } from './components/SettingsView';
import { DocumentViewerModal } from './components/DocumentViewerModal';

const NAV_ITEMS: Array<{ id: NavModuleId; label: string; icon: React.FC<{ className?: string }> }> = [
  { id: 'command-center', label: 'Command Center', icon: LayoutDashboard },
  { id: 'digital-twin', label: 'Highway Digital Twin', icon: Compass },
  { id: 'copilot', label: 'AI Engineering Copilot', icon: Bot },
  { id: 'documents', label: 'Document Intelligence', icon: FileSearch },
  { id: 'audit', label: 'Engineering Audit', icon: ShieldAlert },
  { id: 'construction', label: 'Construction Monitoring', icon: Activity },
  { id: 'risk', label: 'Predictive Risk', icon: TrendingUp },
  { id: 'cost', label: 'Cost Assurance', icon: Calculator },
  { id: 'environment', label: 'Environmental Intelligence', icon: Leaf },
  { id: 'reports', label: 'Compliance & Reports', icon: FileText },
  { id: 'settings', label: 'Settings', icon: Settings },
];

export function App() {
  const [activeModule, setActiveModule] = useState<NavModuleId>('command-center');
  const [dashboard, setDashboard] = useState<DashboardData | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [ingesting, setIngesting] = useState(false);
  const [globalChainage, setGlobalChainage] = useState('');
  const [viewerDoc, setViewerDoc] = useState<{ id: number; page: number } | null>(null);

  const loadDashboard = () => {
    setLoading(true);
    apiGet<DashboardData>('/api/dashboard')
      .then((d) => {
        setDashboard(d);
        setError(null);
      })
      .catch((e) => setError(e.message))
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    loadDashboard();
  }, []);

  const handleIngest = async () => {
    setIngesting(true);
    try {
      await apiPost('/api/documents/ingest');
      loadDashboard();
    } finally {
      setIngesting(false);
    }
  };

  const handleGlobalChainageSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (globalChainage.trim()) {
      setActiveModule('digital-twin');
    }
  };

  return (
    <div className="flex min-h-screen bg-[#0B0F17] text-slate-100">
      {/* Left Sidebar */}
      <aside className="hidden w-64 shrink-0 flex-col border-r border-slate-800/90 bg-[#0D131F] lg:flex">
        <div className="border-b border-slate-800/90 px-4 py-4">
          <BrandLogo />
        </div>
        <nav className="flex-1 space-y-1 p-3 overflow-y-auto">
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon;
            const active = activeModule === item.id;
            return (
              <button
                key={item.id}
                onClick={() => setActiveModule(item.id)}
                className={`flex w-full items-center gap-2.5 rounded-md px-3 py-2 text-xs font-medium transition ${
                  active
                    ? 'bg-blue-600/20 text-blue-300 border border-blue-500/30'
                    : 'text-slate-400 hover:bg-slate-800/60 hover:text-slate-200 border border-transparent'
                }`}
              >
                <Icon className={`h-4 w-4 shrink-0 ${active ? 'text-blue-400' : 'text-slate-500'}`} />
                <span>{item.label}</span>
              </button>
            );
          })}
        </nav>
        <div className="border-t border-slate-800/90 p-3 text-[11px] text-slate-500">
          NH-753B • Ch. 116+670 to 172+900
        </div>
      </aside>

      {/* Main Content Area */}
      <div className="flex flex-1 flex-col min-w-0">
        {/* Top Bar */}
        <header className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-800/90 bg-[#0D131F]/90 px-5 py-3 backdrop-blur">
          <div className="flex items-center gap-3">
            <div className="lg:hidden">
              <BrandLogo compact />
            </div>
            <div>
              <div className="text-[11px] font-medium uppercase tracking-wider text-slate-400">Active Corridor</div>
              <div className="text-xs font-semibold text-slate-100">
                {dashboard?.project.name || 'NH-753B (GJ/MH Border–Sagbara–Dediapada–Netrang)'}
              </div>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-3">
            <form onSubmit={handleGlobalChainageSubmit} className="relative">
              <Search className="absolute left-2.5 top-2 h-3.5 w-3.5 text-slate-400" />
              <input
                value={globalChainage}
                onChange={(e) => setGlobalChainage(e.target.value)}
                placeholder="Jump to chainage (120+620)..."
                className="w-48 rounded border border-slate-700 bg-[#0B0F17] py-1.5 pl-8 pr-2.5 font-mono text-xs text-slate-100 focus:border-blue-500 focus:outline-none"
              />
            </form>

            {dashboard && (
              <div className="flex items-center gap-2 text-[11px]">
                <span
                  className={`rounded border px-2 py-1 font-medium ${
                    dashboard.ai_status.gemini_configured
                      ? 'border-emerald-500/30 bg-emerald-500/10 text-emerald-300'
                      : 'border-amber-500/30 bg-amber-500/10 text-amber-300'
                  }`}
                >
                  AI: {dashboard.ai_status.gemini_configured ? 'Gemini Ready' : 'Deterministic Fallback'}
                </span>
                <span className="rounded border border-slate-700 bg-slate-800/70 px-2 py-1 font-mono text-slate-300">
                  Docs: {dashboard.metrics.documents_indexed.value ?? 0}
                </span>
              </div>
            )}
          </div>
        </header>

        {/* Free-Tier Temporary Storage Notice */}
        {dashboard?.free_tier_demo && (
          <div className="border-b border-amber-500/30 bg-amber-500/10 px-5 py-2 text-xs text-amber-200">
            <strong>DEMO MODE</strong> — Render Free uses temporary storage. Changes, uploads, and generated records may be lost when the service restarts or spins down. The original indexed NHAI dataset is restored from its deployment baseline.
          </div>
        )}

        {/* Mobile Nav Bar */}
        <div className="flex gap-1 overflow-x-auto border-b border-slate-800 bg-[#0D131F] px-3 py-2 lg:hidden">
          {NAV_ITEMS.map((item) => (
            <button
              key={item.id}
              onClick={() => setActiveModule(item.id)}
              className={`shrink-0 rounded px-2.5 py-1 text-xs font-medium ${
                activeModule === item.id ? 'bg-blue-600 text-white' : 'text-slate-400'
              }`}
            >
              {item.label}
            </button>
          ))}
        </div>

        {/* Module Canvas */}
        <main className="flex-1 overflow-y-auto p-5">
          {loading && !dashboard && (
            <div className="rounded-lg border border-slate-800 bg-[#111827] p-8 text-center text-xs text-slate-400">
              Initializing ROADMIND AI workspace...
            </div>
          )}
          {error && (
            <div className="rounded-lg border border-red-500/40 bg-red-500/10 p-4 text-xs text-red-300">
              Backend connection error: {error}
            </div>
          )}

          {dashboard && (
            <>
              {activeModule === 'command-center' && (
                <CommandCenter
                  data={dashboard}
                  onNavigate={setActiveModule}
                  onTriggerIngest={handleIngest}
                  ingesting={ingesting}
                />
              )}
              {activeModule === 'digital-twin' && (
                <DigitalTwin
                  initialSearch={globalChainage}
                  onOpenDocument={(id, page) => setViewerDoc({ id, page: page || 1 })}
                />
              )}
              {activeModule === 'copilot' && (
                <CopilotView onOpenDocument={(id, page) => setViewerDoc({ id, page: page || 1 })} />
              )}
              {activeModule === 'documents' && (
                <DocumentsView onOpenDocument={(id, page) => setViewerDoc({ id, page: page || 1 })} />
              )}
              {activeModule === 'audit' && <AuditView />}
              {activeModule === 'construction' && <ConstructionView />}
              {activeModule === 'risk' && <RiskView />}
              {activeModule === 'cost' && <CostView />}
              {activeModule === 'environment' && <EnvironmentView />}
              {activeModule === 'reports' && <ReportsView />}
              {activeModule === 'settings' && <SettingsView data={dashboard} />}
            </>
          )}
        </main>
      </div>

      {viewerDoc && (
        <DocumentViewerModal
          documentId={viewerDoc.id}
          initialPage={viewerDoc.page}
          onClose={() => setViewerDoc(null)}
        />
      )}
    </div>
  );
}

export default App;
