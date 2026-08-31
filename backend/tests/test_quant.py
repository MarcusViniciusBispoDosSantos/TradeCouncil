import asyncio
from app.brokers.demo import DemoBroker
from app.agents.quant import analyze_bars


def test_quant_produces_bounded_score():
    bars = asyncio.run(DemoBroker().get_bars("NVDA"))
    result = analyze_bars(bars)
    assert -1 <= result.quant_score <= 1
    assert result.price > 0
    assert result.rsi >= 0
