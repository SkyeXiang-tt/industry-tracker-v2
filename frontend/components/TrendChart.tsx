"use client";

import { useEffect, useMemo, useState } from "react";
import { fetchTrend } from "@/lib/api";

interface TrendPoint {
  period: string; // "2025-01"
  count: number;
}

interface TrendData {
  [dimension: string]: TrendPoint[];
}

const COLORS: Record<string, string> = {
  national_funding: "#ef4444",
  pilot: "#f59e0b",
  local_funding: "#10b981",
  pe_financing: "#3b82f6",
  policy_tracking: "#8b5cf6",
};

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

export default function TrendChart({ industryCode }: { industryCode?: string }) {
  const [data, setData] = useState<TrendData>({});
  const [loading, setLoading] = useState(true);
  const [hoverIdx, setHoverIdx] = useState<number | null>(null);

  useEffect(() => {
    let active = true;
    setLoading(true);
    fetchTrend(industryCode)
      .then((res) => {
        if (!active) return;
        setData(res.trends || {});
      })
      .catch(() => {
        if (active) setData({});
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [industryCode]);

  const periods = useMemo(() => {
    const set = new Set<string>();
    Object.values(data).forEach((arr) => arr.forEach((p) => set.add(p.period)));
    return Array.from(set).sort();
  }, [data]);

  const maxCount = useMemo(() => {
    let m = 0;
    Object.values(data).forEach((arr) =>
      arr.forEach((p) => {
        if (p.count > m) m = p.count;
      })
    );
    return Math.max(m, 1);
  }, [data]);

  const dims = useMemo(
    () => DIM_ORDER.filter((d) => data[d] && data[d].length > 0),
    [data]
  );

  const isEmpty = !loading && (periods.length === 0 || dims.length === 0);

  // SVG geometry
  const width = 600;
  const height = 220;
  const padding = { top: 20, right: 20, bottom: 36, left: 40 };
  const innerW = width - padding.left - padding.right;
  const innerH = height - padding.top - padding.bottom;

  const xFor = (i: number) => {
    if (periods.length <= 1) return padding.left + innerW / 2;
    return padding.left + (i * innerW) / (periods.length - 1);
  };
  const yFor = (v: number) => padding.top + innerH - (v / maxCount) * innerH;

  // Y-axis ticks (4 segments)
  const yTicks = useMemo(() => {
    const steps = 4;
    return Array.from({ length: steps + 1 }, (_, i) => {
      const v = Math.round((maxCount * i) / steps);
      return { v, y: yFor(v) };
    });
  }, [maxCount]);

  // periods to short label "MM"
  const periodToShort = (p: string) => {
    const parts = p.split("-");
    return parts.length >= 2 ? `${parseInt(parts[1], 10)}月` : p;
  };

  // Build per-dim series indexed by period order
  const seriesByDim = useMemo(() => {
    const map: Record<string, (number | null)[]> = {};
    dims.forEach((d) => {
      const m = new Map<string, number>();
      (data[d] || []).forEach((p) => m.set(p.period, p.count));
      map[d] = periods.map((per) => (m.has(per) ? (m.get(per) as number) : null));
    });
    return map;
  }, [dims, data, periods]);

  return (
    <div className="border border-ink-300/60 rounded-xl bg-white p-4">
      <div className="flex items-baseline justify-between mb-3">
        <div className="text-sm font-semibold text-ink-900">12 个月信号趋势</div>
        <div className="text-xs text-ink-500">
          {industryCode ? `产业 ${industryCode}` : "全部产业合计"}
        </div>
      </div>

      {loading && <div className="text-sm text-ink-500 py-10 text-center">加载中…</div>}

      {isEmpty && (
        <div className="text-sm text-ink-500 py-10 text-center">暂无趋势数据</div>
      )}

      {!loading && !isEmpty && (
        <>
          <div className="w-full">
            <svg
              viewBox={`0 0 ${width} ${height}`}
              className="w-full h-[220px]"
              preserveAspectRatio="none"
              onMouseLeave={() => setHoverIdx(null)}
            >
              {/* Y grid + ticks */}
              {yTicks.map((t, i) => (
                <g key={`yt-${i}`}>
                  <line
                    x1={padding.left}
                    x2={width - padding.right}
                    y1={t.y}
                    y2={t.y}
                    stroke="#e2e8f0"
                    strokeDasharray={i === 0 ? "0" : "3 3"}
                  />
                  <text
                    x={padding.left - 6}
                    y={t.y + 3}
                    textAnchor="end"
                    fontSize="10"
                    fill="#64748b"
                  >
                    {t.v}
                  </text>
                </g>
              ))}

              {/* X axis labels */}
              {periods.map((p, i) => (
                <text
                  key={`xl-${p}`}
                  x={xFor(i)}
                  y={height - padding.bottom + 16}
                  textAnchor="middle"
                  fontSize="10"
                  fill="#64748b"
                >
                  {periodToShort(p)}
                </text>
              ))}

              {/* Hover guide */}
              {hoverIdx !== null && (
                <line
                  x1={xFor(hoverIdx)}
                  x2={xFor(hoverIdx)}
                  y1={padding.top}
                  y2={height - padding.bottom}
                  stroke="#cbd5e1"
                  strokeDasharray="2 3"
                />
              )}

              {/* Lines */}
              {dims.map((dim) => {
                const series = seriesByDim[dim];
                const pts: string[] = [];
                series.forEach((v, i) => {
                  if (v !== null) pts.push(`${xFor(i)},${yFor(v)}`);
                });
                if (pts.length === 0) return null;
                return (
                  <g key={`line-${dim}`}>
                    <polyline
                      points={pts.join(" ")}
                      fill="none"
                      stroke={COLORS[dim]}
                      strokeWidth={1.8}
                      strokeLinejoin="round"
                      strokeLinecap="round"
                    />
                    {series.map((v, i) =>
                      v === null ? null : (
                        <circle
                          key={`c-${dim}-${i}`}
                          cx={xFor(i)}
                          cy={yFor(v)}
                          r={hoverIdx === i ? 3.2 : 2.2}
                          fill="#fff"
                          stroke={COLORS[dim]}
                          strokeWidth={1.6}
                        />
                      )
                    )}
                  </g>
                );
              })}

              {/* Hover hit areas */}
              {periods.map((_, i) => {
                const half =
                  periods.length > 1 ? innerW / (periods.length - 1) / 2 : innerW / 2;
                return (
                  <rect
                    key={`hit-${i}`}
                    x={xFor(i) - half}
                    y={padding.top}
                    width={half * 2}
                    height={innerH}
                    fill="transparent"
                    onMouseEnter={() => setHoverIdx(i)}
                  />
                );
              })}
            </svg>
          </div>

          {/* Tooltip-ish summary for hovered period */}
          {hoverIdx !== null && (
            <div className="mt-2 text-xs text-ink-700 flex flex-wrap gap-x-4 gap-y-1">
              <span className="text-ink-500">
                {periods[hoverIdx]}
              </span>
              {dims.map((dim) => {
                const v = seriesByDim[dim][hoverIdx];
                if (v === null) return null;
                return (
                  <span key={`tip-${dim}`} className="inline-flex items-center gap-1">
                    <span
                      className="inline-block w-2 h-2 rounded-full"
                      style={{ backgroundColor: COLORS[dim] }}
                    />
                    {DIM_LABELS[dim] ?? dim}
                    <span className="tabular-nums font-medium">{v}</span>
                  </span>
                );
              })}
            </div>
          )}

          {/* Legend */}
          <div className="mt-3 flex flex-wrap gap-x-4 gap-y-1 text-xs text-ink-700">
            {DIM_ORDER.map((dim) => (
              <span key={`lg-${dim}`} className="inline-flex items-center gap-1.5">
                <span
                  className="inline-block w-3 h-0.5"
                  style={{ backgroundColor: COLORS[dim] }}
                />
                <span className={dims.includes(dim) ? "" : "text-ink-300"}>
                  {DIM_LABELS[dim]}
                </span>
              </span>
            ))}
          </div>
        </>
      )}
    </div>
  );
}
