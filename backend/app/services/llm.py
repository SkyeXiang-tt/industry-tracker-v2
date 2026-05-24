"""LLM 调用封装：批量结构化字段抽取，可选 JSON 模式。"""
from __future__ import annotations

import json
from typing import Any, Optional

from openai import OpenAI
from tenacity import retry, stop_after_attempt, wait_exponential

from app.core.config import settings
from app.utils.logging import logger


class LLMService:
    def __init__(self) -> None:
        self._client: Optional[OpenAI] = None

    @property
    def client(self) -> OpenAI:
        if self._client is None:
            if not settings.LLM_API_KEY:
                raise RuntimeError("LLM_API_KEY 未配置，无法调用 LLM。")
            self._client = OpenAI(
                api_key=settings.LLM_API_KEY,
                base_url=settings.LLM_BASE_URL,
                timeout=settings.LLM_TIMEOUT,
            )
        return self._client

    @property
    def available(self) -> bool:
        return bool(settings.LLM_API_KEY)

    @retry(stop=stop_after_attempt(3), wait=wait_exponential(min=2, max=10))
    def chat_json(
        self,
        *,
        system_prompt: str,
        user_content: str,
        model: Optional[str] = None,
        temperature: float = 0.1,
    ) -> dict[str, Any]:
        """请求 JSON 输出。LLM 不可用时返回 {}（调用方应能容忍）。"""
        if not self.available:
            return {}
        try:
            resp = self.client.chat.completions.create(
                model=model or settings.LLM_MODEL,
                temperature=temperature,
                response_format={"type": "json_object"},
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_content},
                ],
            )
            text = resp.choices[0].message.content or "{}"
            return json.loads(text)
        except Exception as exc:
            logger.warning(f"LLM 调用失败：{exc}")
            return {}

    def extract_batch(
        self,
        *,
        dimension: str,
        items: list[dict[str, Any]],
        schema_hint: str,
        industry_hint: Optional[str] = None,
    ) -> list[dict[str, Any]]:
        """对一批候选记录做结构化字段提取。
        items: [{"id": "..", "title": "..", "snippet": ".."}]
        返回：[{"id": "..", "fields": {...}, "is_relevant": bool, "reason": ".."}]
        若 LLM 不可用，则返回每条 is_relevant=True 的占位。
        """
        if not self.available:
            return [{"id": it["id"], "fields": {}, "is_relevant": True, "reason": "no_llm"} for it in items]

        system_prompt = (
            "你是产业投研信号识别助手。给定一组候选信息，"
            f"从中识别与维度【{dimension}】相关的实质性信号，并按要求输出 JSON。"
            "如不相关，is_relevant 为 false。"
            f"\n字段定义：\n{schema_hint}"
        )
        if industry_hint:
            system_prompt += f"\n相关产业关键词：{industry_hint}"

        user_content = json.dumps({"items": items}, ensure_ascii=False)
        out = self.chat_json(system_prompt=system_prompt, user_content=user_content, temperature=0.1)
        results = out.get("results") if isinstance(out, dict) else None
        if not isinstance(results, list):
            return [{"id": it["id"], "fields": {}, "is_relevant": True, "reason": "fallback"} for it in items]
        # 与输入对齐
        by_id = {r.get("id"): r for r in results if isinstance(r, dict)}
        return [
            {
                "id": it["id"],
                "fields": (by_id.get(it["id"]) or {}).get("fields", {}),
                "is_relevant": (by_id.get(it["id"]) or {}).get("is_relevant", True),
                "reason": (by_id.get(it["id"]) or {}).get("reason", ""),
            }
            for it in items
        ]


llm_service = LLMService()
