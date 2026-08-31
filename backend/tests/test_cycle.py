import asyncio
from app.brokers.demo import DemoBroker
from app.config import Settings
from app.agents.orchestrator import TradeCouncil


def test_cycle_screens_before_agents():
    s = Settings(_env_file=None, demo_mode=True, featherless_api_key="")
    council = TradeCouncil(DemoBroker(), s)
    result = asyncio.run(council.run_cycle(["NVDA", "AAPL", "TSLA", "SPY"]))
    assert len(result.results) == 4
    assert len(result.analyzed_with_ai) <= s.ai_max_candidates_per_cycle
    assert result.best_symbol is not None
