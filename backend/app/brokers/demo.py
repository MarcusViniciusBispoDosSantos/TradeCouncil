from __future__ import annotations

import hashlib
import math
import random
from datetime import date, timedelta
from .base import Broker


DEMO = {
    "SPY": (651.20, 0.00010, ["SPY holds gains as large-cap technology leads broad market", "Investors watch economic data after resilient session"]),
    "QQQ": (585.45, 0.00035, ["Nasdaq-linked ETF rises with semiconductor strength", "Growth shares extend momentum into afternoon trade"]),
    "NVDA": (192.84, 0.00100, ["NVIDIA shares advance as AI infrastructure demand remains strong", "Chip sector gains after positive data-center commentary"]),
    "AAPL": (232.18, 0.00015, ["Apple suppliers prepare for seasonal product ramp", "Services growth stays in focus for investors"]),
    "TSLA": (341.72, -0.00030, ["Tesla faces renewed pricing pressure in key EV markets", "EV shares mixed as competition intensifies"]),
    "MSFT": (521.10, 0.00025, ["Microsoft cloud and AI spending remain in focus", "Enterprise software group trades higher"]),
}


def _next_friday_near(days: int) -> date:
    d = date.today() + timedelta(days=days)
    while d.weekday() != 4:
        d += timedelta(days=1)
    return d


def _occ(root: str, expiry: date, typ: str, strike: float) -> str:
    return f"{root}{expiry:%y%m%d}{'C' if typ == 'call' else 'P'}{int(round(strike * 1000)):08d}"


class DemoBroker(Broker):
    async def get_account(self) -> dict:
        return {"equity": "101842.35", "last_equity": "101106.70", "buying_power": "198760.00", "cash": "78110.42", "status": "ACTIVE", "paper": True}

    async def get_positions(self) -> list[dict]:
        expiry = _next_friday_near(19)
        return [
            {"symbol": _occ("SPY", expiry, "call", 655), "qty": "1", "asset_class": "us_option", "market_value": "612.00", "unrealized_pl": "74.00", "unrealized_plpc": "0.1375"},
        ]

    async def get_bars(self, symbol: str) -> list[dict]:
        symbol = symbol.upper()
        base, drift, _ = DEMO.get(symbol, (100.0, 0.0015, ["No major demo headlines."]))
        seed = int(hashlib.sha1(symbol.encode()).hexdigest()[:8], 16)
        bars: list[dict] = []
        rng = random.Random(seed)
        price = base / ((1 + drift) ** 50)
        for i in range(60):
            # Deterministic but market-like movement: trend + cyclical pressure + seeded noise.
            # The seed keeps screenshots/tests repeatable without creating unrealistically monotonic bars.
            wave = math.sin((i + (seed % 11)) / 5.0) * 0.0016
            shock = rng.gauss(0.0, 0.0025)
            price *= 1 + drift + wave + shock
            close = price
            bars.append({"t": f"demo-{i}", "o": close * 0.998, "h": close * 1.004, "l": close * 0.996, "c": close, "v": 1_000_000 + (seed % 200_000) + i * 4300})
        factor = base / bars[-1]["c"]
        for b in bars:
            for key in ("o", "h", "l", "c"):
                b[key] = round(b[key] * factor, 4)
        return bars

    async def get_news(self, symbol: str) -> list[str]:
        return DEMO.get(symbol.upper(), (0, 0, ["No major demo headlines."]))[2]

    async def get_option_chain(self, symbol: str) -> list[dict]:
        symbol = symbol.upper()
        spot = DEMO.get(symbol, (100.0, 0, []))[0]
        expiries = [_next_friday_near(14), _next_friday_near(21), _next_friday_near(30)]
        step = 5 if spot > 250 else 2.5 if spot > 120 else 1
        center = round(spot / step) * step
        chain: list[dict] = []
        for expiry in expiries:
            dte = max((expiry - date.today()).days, 1)
            for typ in ("call", "put"):
                for offset in range(-4, 5):
                    strike = center + offset * step
                    moneyness = (spot - strike) / max(spot, 1)
                    delta = 0.50 + moneyness * 4.8 if typ == "call" else -0.50 + moneyness * 4.8
                    delta = max(0.08, min(0.92, delta)) if typ == "call" else min(-0.08, max(-0.92, delta))
                    extrinsic = max(0.55, spot * (0.012 + dte / 365 * 0.05) * math.exp(-abs(offset) * 0.28))
                    intrinsic = max(0, spot - strike) if typ == "call" else max(0, strike - spot)
                    mid = max(0.35, intrinsic + extrinsic)
                    spread = max(0.06, min(0.42, mid * (0.045 + abs(offset) * 0.007)))
                    bid = max(0.01, mid - spread / 2)
                    ask = mid + spread / 2
                    oi = max(80, 1900 - abs(offset) * 220 + (expiry.day % 5) * 35)
                    volume = max(20, 680 - abs(offset) * 78)
                    chain.append({
                        "symbol": _occ(symbol, expiry, typ, strike), "expiration": expiry.isoformat(), "option_type": typ, "strike": strike,
                        "bid": round(bid, 2), "ask": round(ask, 2), "delta": round(delta, 3), "gamma": 0.018,
                        "theta": round(-0.04 - dte * 0.0015, 4), "iv": round(0.27 + abs(offset) * 0.012, 3), "open_interest": oi, "volume": volume,
                    })
        return chain

    async def submit_option_order(self, *, symbol: str, qty: int, limit_price: float, client_order_id: str) -> dict:
        return {"id": "demo-order-" + client_order_id[-8:], "client_order_id": client_order_id, "symbol": symbol, "qty": str(qty), "side": "buy", "type": "limit", "limit_price": f"{limit_price:.2f}", "time_in_force": "day", "status": "accepted", "paper": True, "transport": "demo"}
