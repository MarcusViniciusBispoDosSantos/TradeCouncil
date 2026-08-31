from __future__ import annotations

import asyncio
import uuid
from datetime import datetime, timezone

from ..brokers.base import Broker
from ..config import Settings
from ..models import AnalysisResponse, CycleResponse, RiskDecision
from ..services.usage import usage_tracker
from ..storage.journal import journal
from .quant import analyze_bars
from .debate import run_debate
from .cio import decide
from .options_selector import select_option
from .risk import evaluate_risk


class TradeCouncil:
    def __init__(self, broker: Broker, settings: Settings) -> None:
        self.broker = broker
        self.s = settings
        self.cache: dict[str, AnalysisResponse] = {}

    async def _screen(self, symbol: str):
        bars, news = await asyncio.gather(self.broker.get_bars(symbol), self.broker.get_news(symbol))
        return analyze_bars(bars), news

    async def analyze(self, symbol: str) -> AnalysisResponse:
        symbol = symbol.upper()
        market, news = await self._screen(symbol)
        bull, bear = await run_debate(self.s, symbol, market, news)
        verdict = await decide(self.s, symbol, market, bull, bear)
        account, positions = await asyncio.gather(self.broker.get_account(), self.broker.get_positions())
        option = None
        if verdict.direction != "NO_TRADE":
            chain = await self.broker.get_option_chain(symbol)
            option = select_option(self.s, verdict, symbol, chain)
        risk = evaluate_risk(self.s, verdict=verdict, candidate=option, account=account, positions=positions)
        response = AnalysisResponse(
            symbol=symbol, market=market, news=news, bull=bull, bear=bear, cio=verdict, option=option, risk=risk,
            timestamp=datetime.now(timezone.utc).isoformat(),
        )
        self.cache[symbol] = response
        journal.append({"event": "analysis", **response.model_dump()})
        return response

    async def run_cycle(self, symbols: list[str]) -> CycleResponse:
        usage_before = usage_tracker.snapshot()
        screened = await asyncio.gather(*(self._screen(s) for s in symbols), return_exceptions=True)
        ranked: list[tuple[str, float]] = []
        preloaded: dict[str, tuple] = {}
        results_by_symbol: dict[str, AnalysisResponse] = {}
        now = datetime.now(timezone.utc).isoformat()
        for symbol, result in zip(symbols, screened):
            if isinstance(result, Exception):
                results_by_symbol[symbol] = AnalysisResponse(symbol=symbol, screened=False, screen_reason=str(result), timestamp=now)
                continue
            market, news = result
            preloaded[symbol] = (market, news)
            ranked.append((symbol, abs(market.quant_score)))

        ranked.sort(key=lambda x: x[1], reverse=True)
        eligible = [s for s, score in ranked if score >= self.s.ai_min_abs_quant_score]
        call_limited = max(0, self.s.ai_max_calls_per_cycle // 3)
        selected = eligible[: min(self.s.ai_max_candidates_per_cycle, call_limited)]
        screened_out = [s for s, _ in ranked if s not in selected]

        async def analyze_preloaded(symbol: str) -> AnalysisResponse:
            market, news = preloaded[symbol]
            bull, bear = await run_debate(self.s, symbol, market, news)
            verdict = await decide(self.s, symbol, market, bull, bear)
            account, positions = await asyncio.gather(self.broker.get_account(), self.broker.get_positions())
            option = None
            if verdict.direction != "NO_TRADE":
                option = select_option(self.s, verdict, symbol, await self.broker.get_option_chain(symbol))
            risk = evaluate_risk(self.s, verdict=verdict, candidate=option, account=account, positions=positions)
            r = AnalysisResponse(symbol=symbol, market=market, news=news, bull=bull, bear=bear, cio=verdict, option=option, risk=risk, timestamp=datetime.now(timezone.utc).isoformat())
            self.cache[symbol] = r
            journal.append({"event": "analysis", **r.model_dump()})
            return r

        analyzed = await asyncio.gather(*(analyze_preloaded(s) for s in selected), return_exceptions=True)
        for symbol, result in zip(selected, analyzed):
            if isinstance(result, Exception):
                results_by_symbol[symbol] = AnalysisResponse(symbol=symbol, screened=False, screen_reason=str(result), timestamp=now)
            else:
                results_by_symbol[symbol] = result

        for symbol in screened_out:
            market, news = preloaded[symbol]
            results_by_symbol[symbol] = AnalysisResponse(
                symbol=symbol, screened=False,
                screen_reason=f"Local screen only: |quant| {abs(market.quant_score):.2f}; AI budget reserved for top {self.s.ai_max_candidates_per_cycle} candidates.",
                market=market, news=news, timestamp=now,
            )

        ordered = [results_by_symbol[s] for s in symbols if s in results_by_symbol]
        approved = [r for r in ordered if r.risk and r.risk.approved]
        best = max(approved, key=lambda r: r.cio.confidence if r.cio else 0).symbol if approved else (selected[0] if selected else None)
        usage_after = usage_tracker.snapshot()
        usage_delta = {k: usage_after[k] - usage_before.get(k, 0) for k in usage_after}
        usage_delta.update({
            "session": usage_after,
            "provider": self.s.llm_provider,
            "max_candidates_per_cycle": self.s.ai_max_candidates_per_cycle,
            "max_calls_per_cycle": self.s.ai_max_calls_per_cycle,
            "note": "Token counts are measured usage. USD credit spend depends on the selected Featherless model price.",
        })
        return CycleResponse(results=ordered, analyzed_with_ai=selected, screened_out=screened_out, best_symbol=best, usage=usage_delta)

    async def execute_cached(self, symbol: str) -> dict:
        symbol = symbol.upper()
        analysis = self.cache.get(symbol)
        if not analysis:
            raise ValueError("Analyze the symbol first.")
        if not analysis.risk or not analysis.risk.approved or not analysis.option:
            raise ValueError("The cached decision is not approved for execution.")
        if not self.s.allow_order_execution:
            return {"submitted": False, "reason": "ALLOW_ORDER_EXECUTION=false", "paper_only": True, "preview": {
                "symbol": analysis.option.symbol, "qty": analysis.risk.quantity, "limit_price": analysis.risk.limit_price,
            }}
        client_order_id = f"tc-{symbol.lower()}-{uuid.uuid4().hex[:18]}"
        order = await self.broker.submit_option_order(symbol=analysis.option.symbol, qty=analysis.risk.quantity, limit_price=analysis.risk.limit_price, client_order_id=client_order_id)
        analysis.order = order
        journal.append({"event": "order", "underlying": symbol, "order": order, "timestamp": datetime.now(timezone.utc).isoformat()})
        return {"submitted": True, "paper_only": True, "order": order}
