"use client";

import useSWR from "swr";
import { useState } from "react";
import { fetcher, type IndustryOut, patchJSON } from "@/lib/api";

const KEYWORD_FIELDS = [
  { key: "funding_keywords", label: "资金关键词" },
  { key: "pilot_keywords", label: "试点关键词" },
  { key: "bond_keywords", label: "专项债关键词" },
  { key: "pe_keywords", label: "PE 关键词" },
  { key: "policy_keywords", label: "政策关键词" },
] as const;

type KwField = (typeof KEYWORD_FIELDS)[number]["key"];

export default function IndustriesPage() {
  const { data, mutate } = useSWR<IndustryOut[]>("/api/industries", fetcher);
  const [active, setActive] = useState<string | null>(null);
  const [edits, setEdits] = useState<Record<string, Record<string, string[]>>>({});

  const onChange = (code: string, field: KwField, raw: string) => {
    const arr = raw
      .split(/[,，\n]/)
      .map((s) => s.trim())
      .filter(Boolean);
    setEdits((prev) => ({ ...prev, [code]: { ...(prev[code] ?? {}), [field]: arr } }));
  };

  const onSave = async (code: string) => {
    const payload = edits[code];
    if (!payload) return;
    await patchJSON(`/industries/${code}`, payload);
    setEdits((prev) => {
      const { [code]: _, ...rest } = prev;
      return rest;
    });
    mutate();
  };

  const getValue = (ind: IndustryOut, field: KwField): string[] => {
    const ed = edits[ind.code]?.[field];
    if (ed) return ed;
    return ((ind as unknown as Record<string, string[]>)[field]) ?? [];
  };

  return (
    <div className="space-y-4">
      <h2 className="text-base font-semibold text-ink-900">产业管理</h2>
      <p className="text-xs text-ink-500">
        编辑各产业的关键词集合（用逗号或换行分隔）。修改保存后会立即生效；下次采集启动时按新关键词匹配。
      </p>

      <div className="space-y-3">
        {(data ?? []).map((ind) => {
          const open = active === ind.code;
          const dirty = !!edits[ind.code];
          return (
            <div key={ind.code} className="border border-ink-300/60 rounded-xl bg-white">
              <button
                className="w-full flex items-center justify-between px-4 py-3 text-left"
                onClick={() => setActive(open ? null : ind.code)}
              >
                <div>
                  <div className="text-sm font-semibold text-ink-900">{ind.name}</div>
                  <div className="text-xs text-ink-500">
                    {ind.code} · {ind.priority} · {ind.enabled ? "启用" : "停用"}
                  </div>
                </div>
                <div className="text-xs text-accent">{open ? "收起" : "展开"}</div>
              </button>
              {open && (
                <div className="px-4 pb-4 space-y-3 border-t border-ink-300/40">
                  {KEYWORD_FIELDS.map((f) => (
                    <div key={f.key}>
                      <div className="text-xs text-ink-700 mb-1">{f.label}</div>
                      <textarea
                        className="w-full text-xs border border-ink-300 rounded p-2 font-mono"
                        rows={2}
                        value={getValue(ind, f.key).join(", ")}
                        onChange={(e) => onChange(ind.code, f.key, e.target.value)}
                      />
                    </div>
                  ))}
                  <div className="flex justify-end">
                    <button
                      disabled={!dirty}
                      onClick={() => onSave(ind.code)}
                      className="text-xs px-3 py-1.5 rounded bg-accent text-white disabled:bg-ink-300 disabled:text-ink-500"
                    >
                      保存
                    </button>
                  </div>
                </div>
              )}
            </div>
          );
        })}
      </div>
    </div>
  );
}
