from __future__ import annotations

import json
from typing import Any
from ..config import Settings
from .usage import usage_tracker


def extract_json(text: str) -> dict[str, Any]:
    cleaned = (text or "").strip()
    if cleaned.startswith("```"):
        lines = cleaned.splitlines()[1:]
        if lines and lines[-1].strip().startswith("```"):
            lines = lines[:-1]
        cleaned = "\n".join(lines).strip()
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        start, end = cleaned.find("{"), cleaned.rfind("}")
        if start >= 0 and end > start:
            return json.loads(cleaned[start : end + 1])
        raise


class FeatherlessClient:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        from openai import AsyncOpenAI
        self.client = AsyncOpenAI(
            api_key=settings.featherless_api_key,
            base_url=settings.featherless_base_url,
            default_headers={"X-Title": "TradeCouncil Options"},
        )

    async def json_chat(self, *, model: str, system: str, payload: dict, max_tokens: int) -> dict[str, Any]:
        response = await self.client.chat.completions.create(
            model=model,
            messages=[
                {"role": "system", "content": system},
                {"role": "user", "content": json.dumps(payload, separators=(",", ":"))},
            ],
            temperature=self.settings.featherless_temperature,
            max_tokens=max_tokens,
        )
        usage = getattr(response, "usage", None)
        usage_tracker.add(
            getattr(usage, "prompt_tokens", 0) if usage else 0,
            getattr(usage, "completion_tokens", 0) if usage else 0,
        )
        content = response.choices[0].message.content or "{}"
        return extract_json(content)
