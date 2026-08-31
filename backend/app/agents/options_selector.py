from __future__ import annotations

from datetime import date
from ..config import Settings
from ..models import CIOVerdict, OptionCandidate


def _dte(expiration: str) -> int:
    return max(0, (date.fromisoformat(expiration) - date.today()).days)


def _to_candidate(raw: dict, underlying: str) -> OptionCandidate | None:
    try:
        q = raw.get("latestQuote") or raw.get("latest_quote") or raw.get("quote") or {}
        g = raw.get("greeks") or {}
        details = raw.get("details") or raw
        bid = float(q.get("bp", q.get("bid_price", raw.get("bid", 0))) or 0)
        ask = float(q.get("ap", q.get("ask_price", raw.get("ask", 0))) or 0)
        if ask <= 0 or ask < bid:
            return None
        mid = (bid + ask) / 2 if bid > 0 else ask
        spread_pct = (ask - bid) / max(mid, 0.01)
        symbol = str(details.get("symbol", raw.get("symbol", "")))
        expiration = str(details.get("expiration_date", raw.get("expiration", "")))
        option_type = str(details.get("type", raw.get("option_type", "call"))).lower()
        strike = float(details.get("strike_price", raw.get("strike", 0)))
        delta = float(g.get("delta", raw.get("delta", 0)) or 0)
        gamma = float(g.get("gamma", raw.get("gamma", 0)) or 0)
        theta = float(g.get("theta", raw.get("theta", 0)) or 0)
        iv = float(raw.get("impliedVolatility", raw.get("implied_volatility", raw.get("iv", 0))) or 0)
        oi = int(float(details.get("open_interest", raw.get("open_interest", 0)) or 0))
        volume = int(float(raw.get("volume", 0) or 0))
        return OptionCandidate(
            symbol=symbol,
            underlying=underlying,
            option_type="put" if option_type == "put" else "call",
            strike=strike,
            expiration=expiration,
            dte=_dte(expiration),
            bid=round(bid, 2),
            ask=round(ask, 2),
            mid=round(mid, 2),
            spread_pct=round(spread_pct, 4),
            delta=round(delta, 4), gamma=round(gamma, 5), theta=round(theta, 5), iv=round(iv, 4),
            open_interest=oi, volume=volume,
        )
    except (ValueError, TypeError):
        return None


def select_option(settings: Settings, verdict: CIOVerdict, underlying: str, chain: list[dict]) -> OptionCandidate | None:
    if verdict.direction == "NO_TRADE":
        return None
    desired_type = "call" if verdict.direction == "CALL" else "put"
    candidates: list[OptionCandidate] = []
    for raw in chain:
        candidate = _to_candidate(raw, underlying)
        if not candidate or candidate.option_type != desired_type:
            continue
        if not (settings.option_min_dte <= candidate.dte <= settings.option_max_dte):
            continue
        if candidate.spread_pct > settings.option_max_bid_ask_spread_pct:
            continue
        if candidate.open_interest < settings.option_min_open_interest:
            continue
        delta_abs = abs(candidate.delta)
        score = (
            abs(delta_abs - settings.option_target_abs_delta) * 2.0
            + abs(candidate.dte - settings.option_target_dte) / max(settings.option_target_dte, 1) * 0.7
            + candidate.spread_pct * 1.8
            - min(candidate.open_interest, 4000) / 4000 * 0.18
            - min(candidate.volume, 1500) / 1500 * 0.10
        )
        candidate.selection_score = round(score, 4)
        candidates.append(candidate)
    return min(candidates, key=lambda x: x.selection_score) if candidates else None
