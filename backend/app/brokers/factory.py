from ..config import Settings
from .base import Broker
from .demo import DemoBroker
from .alpaca import AlpacaBroker


def create_broker(settings: Settings) -> Broker:
    if settings.demo_mode:
        return DemoBroker()
    if not settings.alpaca_api_key or not settings.alpaca_secret_key:
        raise RuntimeError("DEMO_MODE=false requires ALPACA_API_KEY and ALPACA_SECRET_KEY")
    return AlpacaBroker(settings)
