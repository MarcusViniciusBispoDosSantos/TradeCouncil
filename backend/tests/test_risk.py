import asyncio
from app.brokers.demo import DemoBroker
from app.config import Settings
from app.models import CIOVerdict
from app.agents.options_selector import select_option
from app.agents.risk import evaluate_risk


def test_risk_gate_approves_reasonable_demo_trade():
    s = Settings(_env_file=None)
    b = DemoBroker()
    chain = asyncio.run(b.get_option_chain("AAPL"))
    candidate = select_option(s, CIOVerdict(direction="CALL", confidence=.82, thesis="x"), "AAPL", chain)
    risk = evaluate_risk(s, verdict=CIOVerdict(direction="CALL", confidence=.82, thesis="x"), candidate=candidate, account=asyncio.run(b.get_account()), positions=[])
    assert candidate is not None
    assert risk.quantity >= 1
    assert risk.max_loss <= s.max_order_premium + 1


def test_risk_gate_vetoes_low_confidence():
    s = Settings(_env_file=None)
    risk = evaluate_risk(s, verdict=CIOVerdict(direction="CALL", confidence=.4, thesis="x"), candidate=None, account={"equity": "100000", "last_equity": "100000"}, positions=[])
    assert not risk.approved
