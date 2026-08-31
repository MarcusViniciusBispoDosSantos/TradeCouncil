import asyncio
from app.brokers.demo import DemoBroker
from app.config import Settings
from app.models import CIOVerdict
from app.agents.options_selector import select_option


def test_selects_liquid_call():
    broker = DemoBroker()
    chain = asyncio.run(broker.get_option_chain("NVDA"))
    candidate = select_option(Settings(_env_file=None), CIOVerdict(direction="CALL", confidence=.8, thesis="x"), "NVDA", chain)
    assert candidate is not None
    assert candidate.option_type == "call"
    assert candidate.open_interest >= 100
