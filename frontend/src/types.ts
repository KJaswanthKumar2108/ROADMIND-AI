export type NavModuleId =
  | 'command-center'
  | 'digital-twin'
  | 'copilot'
  | 'documents'
  | 'audit'
  | 'construction'
  | 'risk'
  | 'cost'
  | 'environment'
  | 'reports'
  | 'settings';

export interface ProjectInfo {
  id: number;
  code: string;
  name: string;
  corridor_section: string;
  highway_number: string;
  state: string;
  scope: string;
  start_chainage: string;
  end_chainage: string;
  start_chainage_m: number;
  end_chainage_m: number;
  design_length_km: number;
  schedule_a_existing_length_km: number | null;
  expected_tcs_intervals: number;
  data_provenance: string;
}

export interface SourceResourceStatus {
  id: number;
  expected_name: string;
  resource_type: string;
  status: string;
  resolved_path: string | null;
  extracted_file_count: number;
  error_message: string | null;
  checked_at: string;
}

export interface DashboardData {
  project: ProjectInfo;
  free_tier_demo?: boolean;
  ai_status: {
    provider: string;
    model: string;
    gemini_configured: boolean;
    mode: string;
  };
  source_resources: SourceResourceStatus[];
  metrics: Record<string, { value: number | null; expected?: number; total?: number; provenance: string }>;
  findings_by_severity: Record<string, number>;
  findings_by_category: Record<string, number>;
  documents_by_category: Record<string, number>;
  chainage_coverage: Array<{
    bucket: string;
    tcs_segments: number;
    assets: number;
    telemetry_points: number;
  }>;
  construction_progress_series: Array<{
    chainage: string;
    layer: string;
    compaction_pct: number | null;
    grading_mm: number | null;
    daily_progress_m: number;
    data_label: string;
  }>;
  recent_findings: Array<{
    id: number;
    finding_code: string;
    title: string;
    severity: string;
    status: string;
    classification: string;
    relevant_chainage: string | null;
    detected_at: string;
  }>;
  critical_findings: Array<{
    id: number;
    finding_code: string;
    title: string;
    severity: string;
    status: string;
    relevant_chainage: string | null;
  }>;
}
