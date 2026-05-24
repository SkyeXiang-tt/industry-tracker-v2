"use client";

import useSWR from "swr";
import { useState } from "react";
import { fetcher, DIMENSION_LABELS, type SignalRecordOut, type IndustryOut } from "@/lib/api";
import { SignalRow } from "@/components/SignalRow";

export default function SignalsPage() {
  const [industry, setIndustry] = useState<string>("");
  const [dimension, setDimension] = useState<string>("");
  const [label, setLabel] = useState<string>("");

  const { data: industries } = useSWR<IndustryOut[]>("/api/industries", fetcher);

  const params = new URLSearchParams();
  if (industry) params.set("industry_code", industry);
  if (dimension) params.set("dimension", dimension);
  if (label) params.set("relevance_label", label);
  params.set("limit", "100");
  const { data: signals, error } = useSWR<SignalRecordOut[]>(
    `/api/signals?${params.toString()}`,
    fetcher
  );

  return (
    <div className="space-y-4">
      <h2 className="text-base font-semibold text-ink-900">信号流</h2>
      <div className="flex flex-wrap gap-2 items-center bg-white border border-ink-300/60 rounded-lg p-3">
        <select
          className="border border-ink-300 rounded px-2 py-1 text-sm"
          value={industry}
          onChange={(e) => setIndustry(e.target.value)}
        >
          <option value="">全部产业</option>
          {(industries ?? []).map((i) => (
            <option key={i.code} value={i.code}>
              {i.name}
            </option>
          ))}
        </select>
        <select
          className="border border-ink-300 rounded px-2 py-1 text-sm"
          value={dimension}
          onChange={(e) => setDimension(e.target.value)}
        >
          <option value="">全部维度</option>
          {Object.entries(DIMENSION_LABELS).map(([k, v]) => (
            <option key={k} value={k}>
              {v}
            </option>
          ))}
        </select>
        <select
          className="border border-ink-300 rounded px-2 py-1 text-sm"
          value={label}
          onChange={(e) => setLabel(e.target.value)}
        >
          <option value="">全部关联度</option>
          <option value="高">高</option>
          <option value="中">中</option>
          <option value="低">低</option>
        </select>
        <div className="ml-auto text-xs text-ink-500">
          共 {signals?.length ?? 0} 条
        </div>
      </div>

      {error && <div className="text-sm text-signal-down">加载失败：{String(error)}</div>}

      <div className="border border-ink-300/60 rounded-xl bg-white px-4">
        {!signals && <div className="text-sm text-ink-500 py-6">加载中…</div>}
        {signals && signals.length === 0 && (
          <div className="text-sm text-ink-500 py-6">无匹配信号</div>
        )}
        {signals?.map((s) => (
          <SignalRow key={s.record_id} s={s} />
        ))}
      </div>
    </div>
  );
}
