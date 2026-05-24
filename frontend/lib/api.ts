"use client";

const API_BASE = "/api";

export interface IndustryOut {
  id: number;
  code: string;
  name: string;
  aliases: string[];
  chain_segments: string[];
  priority_regions: string[];
  priority: string;
  enabled: boolean;
}

export interface SignalRecordOut {
  id: number;
  record_id: string;
  industry_code?: string | null;
  dimension: string;
  sub_type?: string | null;
  title: string;
  summary?: string | null;
  source_name?: string | null;
  source_level?: string | null;
  region?: string | null;
  url: string;
  published_at?: string | null;
  collected_at: string;
  relevance_score: number;
  relevance_label: string;
  signals: string[];
  extracted_data: Record<string, unknown>;
  review_status: string;
}

export interface DashboardOverview {
  industry_code: string;
  industry_name: string;
  dimension: string;
  last_signal_at?: string | null;
  last_30d_count: number;
  prev_30d_count: number;
  trend: "up" | "down" | "flat";
  high_relevance_count: number;
  light: "green" | "yellow" | "gray";
  latest_signals: SignalRecordOut[];
}

export interface IndustryRadar {
  industry_code: string;
  industry_name: string;
  dimensions: Record<string, number>;
  overall_score: number;
  stage_label: string;
  updated_at: string;
}

export interface CollectionRunOut {
  id: number;
  run_id: string;
  dimension: string;
  trigger: string;
  status: string;
  started_at: string;
  finished_at?: string | null;
  duration_ms?: number | null;
  record_count: number;
  new_count: number;
  error?: string | null;
  stats: Record<string, unknown>;
}

export const fetcher = async <T,>(url: string): Promise<T> => {
  const r = await fetch(url, { cache: "no-store" });
  if (!r.ok) throw new Error(`HTTP ${r.status}`);
  return r.json();
};

export async function postJSON<T>(path: string, body: unknown): Promise<T> {
  const r = await fetch(`${API_BASE}${path}`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  if (!r.ok) throw new Error(`HTTP ${r.status}`);
  return r.json();
}

export async function patchJSON<T>(path: string, body: unknown): Promise<T> {
  const r = await fetch(`${API_BASE}${path}`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  if (!r.ok) throw new Error(`HTTP ${r.status}`);
  return r.json();
}

export async function fetchTrend(industryCode?: string): Promise<any> {
  const params = industryCode ? `?industry_code=${industryCode}` : "";
  const r = await fetch(`${API_BASE}/dashboard/trend${params}`, { cache: "no-store" });
  if (!r.ok) throw new Error(`HTTP ${r.status}`);
  return r.json();
}

export async function fetchAmountSummary(): Promise<any> {
  const r = await fetch(`${API_BASE}/dashboard/amount-summary`, { cache: "no-store" });
  if (!r.ok) throw new Error(`HTTP ${r.status}`);
  return r.json();
}

export const DIMENSION_LABELS: Record<string, string> = {
  national_funding: "国家资金",
  pilot: "试点",
  local_funding: "专项债",
  pe_financing: "PE 融资",
  policy_tracking: "政策追踪",
};

export { API_BASE };
