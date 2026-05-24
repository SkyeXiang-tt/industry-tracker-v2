"use client";

import useSWR from "swr";
import { useMemo } from "react";
import {
  fetcher,
  type DashboardOverview,
  type IndustryRadar,
} from "@/lib/api";
import { SignalLight } from "@/components/SignalLight";
import { RadarPanel } from "@/components/RadarPanel";
import { SignalRow } from "@/components/SignalRow";
import TrendChart from "@/components/TrendChart";
import AmountPanel from "@/components/AmountPanel";

export default function HomePage() {
  const { data: overview, error: overviewErr } = useSWR<DashboardOverview[]>(
    "/api/dashboard/overview",
    fetcher,
    { refreshInterval: 60_000 }
  );
  const { data: radarData } = useSWR<IndustryRadar[]>(
    "/api/dashboard/radar",
    fetcher,
    { refreshInterval: 120_000 }
  );

  const grouped = useMemo(() => {
    const m = new Map<string, DashboardOverview[]>();
    (overview ?? []).forEach((o) => {
      const arr = m.get(o.industry_code) ?? [];
      arr.push(o);
      m.set(o.industry_code, arr);
    });
    return m;
  }, [overview]);

  const latestSignals = useMemo(() => {
    const all = (overview ?? []).flatMap((o) => o.latest_signals);
    const seen = new Set<string>();
    const dedup = all.filter((s) => {
      if (seen.has(s.record_id)) return false;
      seen.add(s.record_id);
      return true;
    });
    dedup.sort(
      (a, b) =>
        new Date(b.published_at ?? b.collected_at).getTime() -
        new Date(a.published_at ?? a.collected_at).getTime()
    );
    return dedup.slice(0, 12);
  }, [overview]);

  if (overviewErr) {
    return (
      <div className="text-sm text-signal-down">
        看板加载失败：{String(overviewErr)}
        <div className="text-ink-500 mt-1">请确认后端 (uvicorn app.main:app) 已启动。</div>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <section>
        <h2 className="text-base font-semibold text-ink-900 mb-3">产业 × 维度 信号灯</h2>
        {!overview && <div className="text-sm text-ink-500">加载中…</div>}
        {overview && grouped.size === 0 && (
          <div className="text-sm text-ink-500">
            尚无数据。请在「采集记录」页手动触发任意一个维度，或等待计划任务执行。
          </div>
        )}
        <div className="space-y-4">
          {Array.from(grouped.entries()).map(([code, items]) => (
            <div key={code} className="border border-ink-300/60 rounded-xl bg-white p-4">
              <div className="flex items-baseline justify-between mb-3">
                <div className="text-sm font-semibold text-ink-900">
                  {items[0]?.industry_name ?? code}
                </div>
                <div className="text-xs text-ink-500">{code}</div>
              </div>
              <div className="grid grid-cols-2 md:grid-cols-5 gap-3">
                {items.map((it) => (
                  <SignalLight key={`${code}-${it.dimension}`} item={it} />
                ))}
              </div>
            </div>
          ))}
        </div>
      </section>

      {radarData && radarData.length > 0 && (
        <section>
          <h2 className="text-base font-semibold text-ink-900 mb-3">产业雷达</h2>
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
            {radarData.map((r) => (
              <RadarPanel key={r.industry_code} data={r} />
            ))}
          </div>
        </section>
      )}

      <section>
        <div className="flex items-baseline justify-between mb-3">
          <h2 className="text-base font-semibold text-ink-900">趋势分析</h2>
          <div className="text-xs text-ink-500">近 12 个月各维度信号数量变化</div>
        </div>
        <TrendChart />
      </section>

      <section>
        <div className="flex items-baseline justify-between mb-3">
          <h2 className="text-base font-semibold text-ink-900">资金概览</h2>
          <div className="text-xs text-ink-500">各产业累计可识别资金总额（按维度拆分）</div>
        </div>
        <AmountPanel />
      </section>

      <section>
        <h2 className="text-base font-semibold text-ink-900 mb-3">最新信号</h2>
        <div className="border border-ink-300/60 rounded-xl bg-white px-4">
          {latestSignals.length === 0 && (
            <div className="text-sm text-ink-500 py-6">暂无信号</div>
          )}
          {latestSignals.map((s) => (
            <SignalRow key={s.record_id} s={s} />
          ))}
        </div>
      </section>
    </div>
  );
}
