from __future__ import annotations

from typing import Any
from ..config import Settings
from ..models import AgentOpinion, CIOVerdict, MarketFeatures
from ..services.featherless import FeatherlessClient


def deterministic_cio(market: MarketFeatures, bull: AgentOpinion, bear: AgentOpinion) -> CIOVerdict:
    directional = market.quant_score * 0.58 + (bull.confidence - bear.confidence) * 0.42
    if directional > 0.16:
        direction = "CALL"
    elif directional < -0.16:
        direction = "PUT"
    else:
        direction = "NO_TRADE"
    confidence = min(0.91, 0.54 + abs(directional) * 0.55)
    conflict = "Low" if abs(bull.confidence - bear.confidence) > 0.12 else "Material"
    return CIOVerdict(
        direction=direction,
        confidence=round(confidence, 3),
        thesis=f"Committee score {directional:+.2f}: quant direction plus adversarial confidence gap. {direction.replace('_', ' ').title()} is preferred only when the evidence clears the decision threshold.",
        conflict=conflict,
    )


def _normalize(data: dict[str, Any], settings: Settings) -> CIOVerdict:
    direction = str(data.get("direction", "NO_TRADE")).upper()
    if direction not in {"CALL", "PUT", "NO_TRADE"}:
        direction = "NO_TRADE"
    return CIOVerdict(
        direction=direction,
        confidence=round(max(0.0, min(1.0, float(data.get("confidence", 0.5)))), 3),
        thesis=str(data.get("thesis", "No thesis."))[:500],
        conflict=str(data.get("conflict", ""))[:160],
        provider="Featherless",
        model=settings.featherless_cio_model,
    )


async def decide(settings: Settings, symbol: str, market: MarketFeatures, bull: AgentOpinion, bear: AgentOpinion) -> CIOVerdict:
    fallback = deterministic_cio(market, bull, bear)
    if not settings.featherless_api_key:
        return fallback
    try:
        client = FeatherlessClient(settings)
        payload = {
            "symbol": symbol,
            "market": market.model_dump(),
            "bull": bull.model_dump(exclude={"provider", "model"}),
            "bear": bear.model_dump(exclude={"provider", "model"}),
            "allowed_directions": ["CALL", "PUT", "NO_TRADE"],
        }
        data = await client.json_chat(
            model=settings.featherless_cio_model,
            system=(
                "You are the CIO judge of a cautious options-trading council. Reconcile the bull and bear cases. "
                "You may choose CALL, PUT, or NO_TRADE only. Prefer NO_TRADE when evidence conflicts. "
                "Return JSON only: direction, confidence, thesis, conflict. Do not invent contracts, strikes, prices, or news."
            ),
            payload=payload,
            max_tokens=settings.featherless_max_cio_tokens,
        )
        return _normalize(data, settings)
    except Exception:
        return fallback
