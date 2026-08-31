from __future__ import annotations

import math
from ..config import Settings
from ..models import CIOVerdict, OptionCandidate, RiskDecision


def evaluate_risk(settings: Settings, *, verdict: CIOVerdict, candidate: OptionCandidate | None, account: dict, positions: list[dict]) -> RiskDecision:
    reasons: list[str] = []
    if verdict.direction == "NO_TRADE":
        return RiskDecision(approved=False, status="NO TRADE", reasons=["CIO chose NO_TRADE."])
    if verdict.confidence < settings.min_cio_confidence:
        reasons.append(f"CIO confidence {verdict.confidence:.0%} is below {settings.min_cio_confidence:.0%} floor.")
    if candidate is None:
        reasons.append("No option contract passed DTE, liquidity, delta and spread filters.")
        return RiskDecision(approved=False, status="VETOED", reasons=reasons)

    equity = float(account.get("equity", account.get("portfolio_value", 0)) or 0)
    last_equity = float(account.get("last_equity", equity) or equity)
    drawdown = max(0.0, (last_equity - equity) / max(last_equity, 1.0))
    if drawdown > settings.max_account_drawdown_pct:
        reasons.append(f"Account drawdown {drawdown:.2%} exceeds circuit breaker {settings.max_account_drawdown_pct:.2%}.")

    option_positions = [p for p in positions if str(p.get("asset_class", "")).lower() in {"us_option", "option"} or len(str(p.get("symbol", ""))) > 12]
    if len(option_positions) >= settings.max_concurrent_option_positions:
        reasons.append(f"Already at max {settings.max_concurrent_option_positions} option positions.")

    if candidate.spread_pct > settings.option_max_bid_ask_spread_pct:
        reasons.append(f"Bid/ask spread {candidate.spread_pct:.1%} is too wide.")
    if candidate.open_interest < settings.option_min_open_interest:
        reasons.append(f"Open interest {candidate.open_interest} is below {settings.option_min_open_interest}.")

    per_contract = candidate.ask * 100
    allowed_by_pct = equity * settings.max_risk_per_trade_pct
    allowed = min(allowed_by_pct, settings.max_order_premium)
    quantity = math.floor(allowed / per_contract) if per_contract > 0 else 0
    if quantity < 1:
        reasons.append(f"One contract costs about ${per_contract:,.0f}, above the current per-trade risk budget ${allowed:,.0f}.")

    estimated = quantity * per_contract
    risk_pct = estimated / max(equity, 1.0)
    approved = not reasons
    return RiskDecision(
        approved=approved,
        status="APPROVED" if approved else "VETOED",
        reasons=reasons or ["All deterministic portfolio, confidence, liquidity and max-loss gates passed."],
        quantity=quantity if approved else max(quantity, 0),
        limit_price=candidate.ask if approved else candidate.ask,
        estimated_premium=round(estimated, 2),
        max_loss=round(estimated, 2),
        risk_pct_equity=round(risk_pct, 5),
    )
