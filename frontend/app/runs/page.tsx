"use client";

import useSWR from "swr";
import { useState } from "react";
import {
  fetcher,
  postJSON,
  DIMENSION_LABELS,
  type CollectionRunOut,
} from "@/lib/api";
import clsx from "clsx";

const STATUS_STYLE: Record<string, string> = {
  success: "bg-signal-high/10 text-signal-high",
  failed: "bg-signal-down/10 text-signal-down",
  partial: "bg-signal-mid/10 text-signal-mid",
  running: "bg-accent-soft text-accent",
};

function fmtTime(iso?: string | null) {
  if (!iso) return "-";
  return iso.replace("T", " ").slice(0, 19);
}

export default function RunsPage() {
  const { data, mutate } = useSWR<CollectionRunOut[]>(
    "/api/runs?limit=50",
    fetcher,
    { refreshInterval: 10_000 }
  );
  const [busy, setBusy] = useState<string | null>(null);
  const [msg, setMsg] = useState<string>("");

  const trigger = async (dimension: string) => {
    setBusy(dimension);
    setMsg("");
    try {
      await postJSON("/runs/trigger", { dimension });
      setMsg(`已触发 ${DIMENSION_LABELS[dimension] ?? dimension}，约 5–60 秒后刷新。`);
      mutate();
    } catch (e) {
      setMsg(`触发失败：${String(e)}`);
    } finally {
      setBusy(null);
    }
  };

  return (
    <div className="space-y-4">
      <h2 className="text-base font-semibold text-ink-900">采集记录</h2>

      <div className="border border-ink-300/60 rounded-xl bg-white p-4">
        <div className="text-xs text-ink-500 mb-2">手动触发：</div>
        <div className="flex flex-wrap gap-2">
          {Object.entries(DIMENSION_LABELS).map(([k, v]) => (
            <button
              key={k}
              disabled={busy === k}
              onClick={() => trigger(k)}
              className="px-3 py-1.5 text-xs rounded border border-accent text-accent hover:bg-accent-soft disabled:opacity-50"
            >
              {busy === k ? "提交中…" : v}
            </button>
          ))}
        </div>
        {msg && <div className="text-xs text-ink-500 mt-2">{msg}</div>}
      </div>

      <div className="border border-ink-300/60 rounded-xl bg-white overflow-hidden">
        <table className="w-full text-sm">
          <thead className="bg-ink-300/20 text-ink-700 text-xs">
            <tr>
              <th className="text-left px-3 py-2">维度</th>
              <th className="text-left px-3 py-2">触发</th>
              <th className="text-left px-3 py-2">状态</th>
              <th className="text-left px-3 py-2">开始</th>
              <th className="text-left px-3 py-2">结束</th>
              <th className="text-right px-3 py-2">总数</th>
              <th className="text-right px-3 py-2">新增</th>
            </tr>
          </thead>
          <tbody>
            {(data ?? []).map((r) => (
              <tr key={r.id} className="border-t border-ink-300/40">
                <td className="px-3 py-2">{DIMENSION_LABELS[r.dimension] ?? r.dimension}</td>
                <td className="px-3 py-2 text-xs text-ink-500">{r.trigger}</td>
                <td className="px-3 py-2">
                  <span
                    className={clsx(
                      "text-[11px] px-1.5 py-0.5 rounded",
                      STATUS_STYLE[r.status] ?? "bg-ink-300 text-ink-700"
                    )}
                  >
                    {r.status}
                  </span>
                </td>
                <td className="px-3 py-2 text-xs text-ink-500 tabular-nums">{fmtTime(r.started_at)}</td>
                <td className="px-3 py-2 text-xs text-ink-500 tabular-nums">{fmtTime(r.finished_at)}</td>
                <td className="px-3 py-2 text-right tabular-nums">{r.record_count}</td>
                <td className="px-3 py-2 text-right tabular-nums text-signal-high">{r.new_count}</td>
              </tr>
            ))}
            {(!data || data.length === 0) && (
              <tr>
                <td colSpan={7} className="px-3 py-6 text-center text-sm text-ink-500">
                  暂无记录
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}
