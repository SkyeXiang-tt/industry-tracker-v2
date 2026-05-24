"use client";

import clsx from "clsx";
import type { SignalRecordOut } from "@/lib/api";
import { DIMENSION_LABELS } from "@/lib/api";

const LABEL_STYLE: Record<string, string> = {
  高: "bg-signal-high/10 text-signal-high",
  中: "bg-signal-mid/10 text-signal-mid",
  低: "bg-signal-low/10 text-signal-low",
};

function fmtDate(iso?: string | null) {
  if (!iso) return "-";
  return iso.slice(0, 10);
}

export function SignalRow({ s }: { s: SignalRecordOut }) {
  return (
    <a
      href={s.url}
      target="_blank"
      rel="noreferrer"
      className="block border-b border-ink-300/40 py-3 hover:bg-accent-soft/40 px-2 -mx-2 rounded"
    >
      <div className="flex items-baseline gap-2">
        <span className={clsx("text-[11px] px-1.5 py-0.5 rounded", LABEL_STYLE[s.relevance_label] ?? "bg-ink-300 text-ink-700")}>
          {s.relevance_label}
        </span>
        <span className="text-xs text-ink-500">
          {DIMENSION_LABELS[s.dimension] ?? s.dimension}
          {s.sub_type ? ` · ${s.sub_type}` : ""}
        </span>
        <span className="text-xs text-ink-500 ml-auto tabular-nums">
          {fmtDate(s.published_at ?? s.collected_at)}
        </span>
      </div>
      <div className="mt-1 text-sm font-medium text-ink-800 line-clamp-2">{s.title}</div>
      {s.summary && <div className="mt-0.5 text-xs text-ink-500 line-clamp-2">{s.summary}</div>}
      <div className="mt-1 text-[11px] text-ink-500 flex flex-wrap gap-x-3">
        {s.source_name && <span>来源：{s.source_name}</span>}
        {s.region && <span>地区：{s.region}</span>}
        {s.industry_code && <span>产业：{s.industry_code}</span>}
        <span>评分 {s.relevance_score}</span>
      </div>
    </a>
  );
}
