"use client";

import {
  PolarAngleAxis,
  PolarGrid,
  Radar,
  RadarChart,
  ResponsiveContainer,
  Tooltip,
} from "recharts";
import type { IndustryRadar } from "@/lib/api";
import { DIMENSION_LABELS } from "@/lib/api";

export function RadarPanel({ data }: { data: IndustryRadar }) {
  const rows = Object.entries(data.dimensions).map(([dim, value]) => ({
    dimension: DIMENSION_LABELS[dim] ?? dim,
    value,
  }));
  return (
    <div className="border border-ink-300/60 rounded-lg p-4 bg-white">
      <div className="flex items-baseline justify-between">
        <div>
          <div className="text-sm font-medium text-ink-800">{data.industry_name}</div>
          <div className="text-xs text-ink-500 mt-0.5">
            综合 {data.overall_score} · {data.stage_label}
          </div>
        </div>
      </div>
      <div className="h-56 mt-2">
        <ResponsiveContainer width="100%" height="100%">
          <RadarChart data={rows} outerRadius="78%">
            <PolarGrid stroke="#e2e8f0" />
            <PolarAngleAxis dataKey="dimension" tick={{ fontSize: 11, fill: "#475569" }} />
            <Radar dataKey="value" stroke="#2563eb" fill="#2563eb" fillOpacity={0.18} />
            <Tooltip />
          </RadarChart>
        </ResponsiveContainer>
      </div>
    </div>
  );
}
