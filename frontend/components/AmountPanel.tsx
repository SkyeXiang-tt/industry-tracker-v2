"use client";

import { useEffect, useMemo, useState } from "react";
import { fetchAmountSummary } from "@/lib/api";

interface IndustryAmount {
  code: string;
  name: string;
  dimensions: Record<string, number>;
  total: number;
}

const DIM_LABELS: Record<string, string> = {
  national_funding: "国家资金",
  pilot: "试点",
  local_funding: "专项债",
  pe_financing: "PE 融资",
  policy_tracking: "政策追踪",
};

const DIM_ORDER = [
  "national_funding",
  "pilot",
  "local_funding",
  "pe_financing",
  "policy_tracking",
];

const DIM_DOT: Record<string, string> = {
  national_funding: "bg-red-500",
  pilot: "bg-amber-500",
  local_funding: "bg-emerald-500",
  pe_financing: "bg-blue-500",
  policy_tracking: "bg-violet-500",
};

// 单位：万元；> 10000 显示为 "亿"，否则 "万"。
function formatAmount(v: number): string {
  if (!v || v <= 0) return "—";
  if (v >= 10000) {
    const yi = v / 10000;
    return `${yi >= 100 ? yi.toFixed(0) : yi.toFixed(2)} 亿`;
  }
  return `${v >= 100 ? v.toFixed(0) : v.toFixed(1)} 万`;
}

export default function AmountPanel() {
  const [industries, setIndustries] = useState<IndustryAmount[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    setLoading(true);
    fetchAmountSummary()
      .then((res) => {
        if (!active) return;
        setIndustries(res.industries || []);
      })
      .catch((e) => {
        if (active) setError(String(e));
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, []);

  const sorted = useMemo(
    () => [...industries].sort((a, b) => (b.total || 0) - (a.total || 0)),
    [industries]
  );

  const grandTotal = useMemo(
    () => sorted.reduce((s, i) => s + (i.total || 0), 0),
    [sorted]
  );

  if (loading) {
    return (
      <div className="border border-ink-300/60 rounded-xl bg-white p-4 text-sm text-ink-500">
        加载中…
      </div>
    );
  }
  if (error) {
    return (
      <div className="border border-ink-300/60 rounded-xl bg-white p-4 text-sm text-signal-down">
        资金概览加载失败：{error}
      </div>
    );
  }
  if (sorted.length === 0) {
    return (
      <div className="border border-ink-300/60 rounded-xl bg-white p-6 text-sm text-ink-500 text-center">
        暂无资金数据
      </div>
    );
  }

  return (
    <div className="space-y-3">
      <div className="text-xs text-ink-500">
        合计 <span className="font-medium text-ink-800 tabular-nums">{formatAmount(grandTotal)}</span>
        ·{" "}
        <span className="tabular-nums">{sorted.length}</span> 个产业
      </div>
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
        {sorted.map((ind) => {
          const totalSafe = ind.total || 0;
          return (
            <div
              key={ind.code}
              className="border border-ink-300/60 rounded-xl bg-white p-4 hover:shadow-sm transition"
            >
              <div className="flex items-baseline justify-between">
                <div className="text-sm font-semibold text-ink-900 truncate">
                  {ind.name}
                </div>
                <div className="text-[11px] text-ink-500 font-mono">{ind.code}</div>
              </div>
              <div className="mt-2 flex items-baseline gap-2">
                <div className="text-2xl font-semibold text-ink-900 tabular-nums">
                  {formatAmount(totalSafe)}
                </div>
                <div className="text-xs text-ink-500">总资金</div>
              </div>

              {/* Stacked bar visualization */}
              <div className="mt-3 h-1.5 w-full rounded-full bg-ink-300/40 overflow-hidden flex">
                {DIM_ORDER.map((dim) => {
                  const v = ind.dimensions?.[dim] ?? 0;
                  if (!v || totalSafe <= 0) return null;
                  const pct = (v / totalSafe) * 100;
                  return (
                    <div
                      key={`bar-${ind.code}-${dim}`}
                      className={DIM_DOT[dim]}
                      style={{ width: `${pct}%` }}
                      title={`${DIM_LABELS[dim]} ${formatAmount(v)}`}
                    />
                  );
                })}
              </div>

              {/* Per-dimension breakdown */}
              <div className="mt-3 grid grid-cols-2 gap-x-3 gap-y-1.5 text-xs">
                {DIM_ORDER.map((dim) => {
                  const v = ind.dimensions?.[dim] ?? 0;
                  return (
                    <div
                      key={`row-${ind.code}-${dim}`}
                      className="flex items-center justify-between"
                    >
                      <span className="inline-flex items-center gap-1.5 text-ink-700">
                        <span
                          className={`inline-block w-1.5 h-1.5 rounded-full ${DIM_DOT[dim]}`}
                        />
                        {DIM_LABELS[dim]}
                      </span>
                      <span
                        className={`tabular-nums ${
                          v > 0 ? "text-ink-900 font-medium" : "text-ink-300"
                        }`}
                      >
                        {formatAmount(v)}
                      </span>
                    </div>
                  );
                })}
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}
