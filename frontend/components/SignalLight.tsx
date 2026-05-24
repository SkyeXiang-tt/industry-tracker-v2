"use client";

import clsx from "clsx";
import type { DashboardOverview } from "@/lib/api";
import { DIMENSION_LABELS } from "@/lib/api";

const LIGHT_STYLE: Record<string, string> = {
  green: "bg-signal-high",
  yellow: "bg-signal-mid",
  gray: "bg-signal-low",
};

const TREND_ICON: Record<string, string> = { up: "▲", down: "▼", flat: "—" };
const TREND_COLOR: Record<string, string> = {
  up: "text-signal-high",
  down: "text-signal-down",
  flat: "text-ink-500",
};

export function SignalLight({ item }: { item: DashboardOverview }) {
  return (
    <div className="border border-ink-300/60 rounded-lg p-3 bg-white hover:shadow-sm transition">
      <div className="flex items-center justify-between">
        <div className="text-sm font-medium text-ink-800">
          {DIMENSION_LABELS[item.dimension] ?? item.dimension}
        </div>
        <span className={clsx("inline-block w-2.5 h-2.5 rounded-full", LIGHT_STYLE[item.light])} />
      </div>
      <div className="mt-2 flex items-baseline gap-2">
        <div className="text-2xl font-semibold text-ink-900 tabular-nums">{item.last_30d_count}</div>
        <div className={clsx("text-xs", TREND_COLOR[item.trend])}>
          {TREND_ICON[item.trend]} {item.prev_30d_count} → {item.last_30d_count}
        </div>
      </div>
      <div className="text-xs text-ink-500 mt-0.5">
        近 30 天 / 高关联 {item.high_relevance_count}
      </div>
    </div>
  );
}
