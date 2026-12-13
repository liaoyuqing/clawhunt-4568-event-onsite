export type EventInfo = { id: string; name: string; timezone: string };
export type Person = { id: string; name: string; role: string; source: string };
export type Area = { id: string; name: string };
export type Material = {
  id: string; name: string; quantity: number; purpose?: string | null;
  provider_type?: string | null; provider_label: string; keeper_id?: string | null;
  keeper_name?: string | null; location?: string | null; area_id?: string | null;
  status: string; is_device: boolean;
};
export type Assignment = {
  id: string; person_id: string; person_name: string; task?: string | null;
  successor_person_id?: string | null; successor_name?: string | null;
};
export type Shift = {
  id: string; name: string; role: string; duties?: string | null;
  area_name?: string | null; start_at: string; end_at: string; required_count: number;
  assigned_count: number; missing: number; status: string; assignments: Assignment[];
};
export type Issue = {
  id: string; title: string; description?: string | null; area_name?: string | null;
  severity: string; status: string; owner_id?: string | null; owner_name?: string | null;
  measures?: string | null; confirmed_by?: string | null; source: string; created_at: string;
};
export type AssetVersion = {
  id: string; asset_id: string; version_no: number; status: string; sha256: string;
  content_text?: string | null; published_at?: string | null;
};
export type Asset = {
  id: string; event_id: string; name: string; kind: string;
  current_version?: AssetVersion | null; versions: AssetVersion[];
};
export type ImpactItem = {
  id: string; ref_type: string; ref_id: string; ref_name: string;
  referenced_version_no: number; current_version_no: number;
  decision?: string | null; decided_by?: string | null;
};
export type ImpactList = {
  asset_id: string; status: string; open_count: number; current_version_no?: number | null;
  items: ImpactItem[];
};
export type Summary = {
  event_id: string; shifts_total: number; gaps: any[]; unresolved_issues: number;
  urgent_unresolved: number; blockers: any[]; pending_handovers: number;
};
