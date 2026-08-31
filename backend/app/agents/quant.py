from __future__ import annotations

import math
from ..models import MarketFeatures


def _sma(values: list[float], n: int) -> float:
    subset = values[-n:]
    return sum(subset) / max(len(subset), 1)


def _rsi(values: list[float], period: int = 14) -> float:
    if len(values) < period + 1:
        return 50.0
    gains, losses = [], []
    for a, b in zip(values[-period - 1 : -1], values[-period:]):
        change = b - a
        gains.append(max(change, 0))
        losses.append(max(-change, 0))
    avg_gain = sum(gains) / period
    avg_loss = sum(losses) / period
    if avg_loss == 0:
        return 100.0
    rs = avg_gain / avg_loss
    return 100 - 100 / (1 + rs)


def analyze_bars(bars: list[dict]) -> MarketFeatures:
    closes = [float(x["c"]) for x in bars if float(x.get("c", 0)) > 0]
    if len(closes) < 20:
        raise ValueError("Need at least 20 bars")
    price = closes[-1]
    fast = _sma(closes, 10)
    slow = _sma(closes, 30 if len(closes) >= 30 else 20)
    rsi = _rsi(closes)
    momentum = (price / closes[-6] - 1.0) * 100 if len(closes) >= 6 else 0.0
    returns = [(b / a - 1.0) for a, b in zip(closes[-21:-1], closes[-20:]) if a]
    variance = sum((x - (sum(returns) / len(returns))) ** 2 for x in returns) / max(len(returns), 1)
    volatility = math.sqrt(max(variance, 0.0)) * 100

    trend_component = max(-1.0, min(1.0, ((fast / slow) - 1.0) * 45))
    momentum_component = max(-1.0, min(1.0, momentum / 3.0))
    if rsi >= 72:
        rsi_component = -0.35
    elif rsi <= 28:
        rsi_component = 0.35
    else:
        rsi_component = (rsi - 50) / 55
    score = max(-1.0, min(1.0, 0.52 * trend_component + 0.36 * momentum_component + 0.12 * rsi_component))

    if abs(score) < 0.12:
        regime = "range / low conviction"
    elif volatility > 1.7:
        regime = "volatile bullish" if score > 0 else "volatile bearish"
    else:
        regime = "trending bullish" if score > 0 else "trending bearish"

    return MarketFeatures(
        price=round(price, 2),
        sma_fast=round(fast, 2),
        sma_slow=round(slow, 2),
        rsi=round(rsi, 1),
        momentum_pct=round(momentum, 2),
        volatility_pct=round(volatility, 2),
        quant_score=round(score, 4),
        regime=regime,
    )
