from __future__ import annotations

import asyncio
from typing import Any

from ..config import Settings
from ..models import AgentOpinion, MarketFeatures
from ..services.featherless import FeatherlessClient


def _news_bias(headlines: list[str]) -> float:
    positive = {"beat", "beats", "upgrade", "growth", "record", "surge", "strong", "approval", "partnership"}
    negative = {"miss", "misses", "downgrade", "lawsuit", "probe", "decline", "warning", "weak", "cut"}
    text = " ".join(headlines).lower()
    return float(sum(text.count(x) for x in positive) - sum(text.count(x) for x in negative))


def deterministic_opinions(market: MarketFeatures, headlines: list[str]) -> tuple[AgentOpinion, AgentOpinion]:
    nb = _news_bias(headlines)
    bull_raw = max(0.0, market.quant_score) + max(0.0, nb) * 0.08 + (0.08 if market.rsi < 68 else -0.03)
    bear_raw = max(0.0, -market.quant_score) + max(0.0, -nb) * 0.08 + (0.10 if market.volatility_pct > 1.6 else 0.02)
    bull_conf = min(0.90, 0.48 + bull_raw * 0.38)
    bear_conf = min(0.90, 0.46 + bear_raw * 0.38)
    bull = AgentOpinion(
        name="Bull Analyst",
        stance="BULLISH" if bull_conf >= 0.56 else "NEUTRAL",
        confidence=round(bull_conf, 3),
        summary=f"Bull case focuses on {market.regime}, {market.momentum_pct:+.2f}% short momentum and supportive technical structure.",
        evidence=[f"Quant score {market.quant_score:+.2f}", f"RSI {market.rsi:.1f}", f"SMA10 {market.sma_fast:.2f} vs SMA30 {market.sma_slow:.2f}"],
    )
    bear = AgentOpinion(
        name="Bear Analyst",
        stance="BEARISH" if bear_conf >= 0.56 else "NEUTRAL",
        confidence=round(bear_conf, 3),
        summary=f"Bear case stresses volatility ({market.volatility_pct:.2f}%), reversal risk and any disagreement between price trend and headlines.",
        evidence=[f"Volatility {market.volatility_pct:.2f}%", f"Momentum {market.momentum_pct:+.2f}%", f"News bias {nb:+.0f}"],
    )
    return bull, bear


def _normalize(data: dict[str, Any], *, name: str, provider: str, model: str) -> AgentOpinion:
    stance = str(data.get("stance", "NEUTRAL")).upper()
    if stance not in {"BULLISH", "BEARISH", "NEUTRAL"}:
        stance = "NEUTRAL"
    confidence = max(0.0, min(1.0, float(data.get("confidence", 0.5))))
    evidence = data.get("evidence") or []
    if not isinstance(evidence, list):
        evidence = [str(evidence)]
    return AgentOpinion(
        name=name,
        stance=stance,
        confidence=round(confidence, 3),
        summary=str(data.get("summary", "No summary."))[:420],
        evidence=[str(x)[:140] for x in evidence[:4]],
        provider=provider,
        model=model,
    )


async def run_debate(settings: Settings, symbol: str, market: MarketFeatures, headlines: list[str]) -> tuple[AgentOpinion, AgentOpinion]:
    fallback = deterministic_opinions(market, headlines)
    if not settings.featherless_api_key:
        return fallback

    client = FeatherlessClient(settings)
    compact = {"symbol": symbol, "market": market.model_dump(), "headlines": headlines[:5]}
    common = "Use only supplied data. Return JSON only with stance, confidence, summary, evidence. confidence is 0..1; evidence is <=4 short strings. Do not invent facts."

    async def bull_call() -> AgentOpinion:
        try:
            data = await client.json_chat(
                model=settings.featherless_analyst_model,
                system="You are a disciplined bullish options analyst. Build the strongest evidence-based bull case, but say NEUTRAL when evidence is weak. " + common,
                payload=compact,
                max_tokens=settings.featherless_max_analyst_tokens,
            )
            return _normalize(data, name="Bull Analyst", provider="Featherless", model=settings.featherless_analyst_model)
        except Exception:
            return fallback[0]

    async def bear_call() -> AgentOpinion:
        try:
            data = await client.json_chat(
                model=settings.featherless_analyst_model,
                system="You are an adversarial bearish options analyst. Find downside/reversal/liquidity risks and challenge the bull case. Say NEUTRAL when evidence is weak. " + common,
                payload=compact,
                max_tokens=settings.featherless_max_analyst_tokens,
            )
            return _normalize(data, name="Bear Analyst", provider="Featherless", model=settings.featherless_analyst_model)
        except Exception:
            return fallback[1]

    return tuple(await asyncio.gather(bull_call(), bear_call()))  # type: ignore[return-value]
