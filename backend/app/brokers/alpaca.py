from __future__ import annotations

import asyncio
import json
import os
import shutil
import uuid
from datetime import date, datetime, timedelta, timezone
import httpx

from .base import Broker
from ..config import Settings


class AlpacaBroker(Broker):
    def __init__(self, settings: Settings) -> None:
        self.s = settings
        self.headers = {"APCA-API-KEY-ID": settings.alpaca_api_key, "APCA-API-SECRET-KEY": settings.alpaca_secret_key}

    async def _get(self, url: str, params: dict | None = None) -> dict | list:
        async with httpx.AsyncClient(timeout=25) as client:
            r = await client.get(url, headers=self.headers, params=params)
            r.raise_for_status()
            return r.json()

    async def get_account(self) -> dict:
        return await self._get(f"{self.s.alpaca_paper_base_url}/v2/account")  # type: ignore[return-value]

    async def get_positions(self) -> list[dict]:
        return await self._get(f"{self.s.alpaca_paper_base_url}/v2/positions")  # type: ignore[return-value]

    async def get_bars(self, symbol: str) -> list[dict]:
        start = (datetime.now(timezone.utc) - timedelta(days=18)).isoformat()
        data = await self._get(
            f"{self.s.alpaca_data_base_url}/v2/stocks/{symbol}/bars",
            {"timeframe": "1Hour", "start": start, "limit": 120, "adjustment": "raw", "feed": "iex"},
        )
        return list((data or {}).get("bars", []))  # type: ignore[union-attr]

    async def get_news(self, symbol: str) -> list[str]:
        data = await self._get(
            f"{self.s.alpaca_data_base_url}/v1beta1/news",
            {"symbols": symbol, "limit": 6, "sort": "desc"},
        )
        return [str(x.get("headline", "")) for x in (data or {}).get("news", []) if x.get("headline")]  # type: ignore[union-attr]

    async def get_option_chain(self, symbol: str) -> list[dict]:
        # Contract metadata (expiration, strike, open interest) comes from the Trading API.
        # Quotes/Greeks/IV come from the Market Data option-chain snapshots endpoint.
        start = date.today() + timedelta(days=self.s.option_min_dte)
        end = date.today() + timedelta(days=self.s.option_max_dte)
        contracts_data = await self._get(
            f"{self.s.alpaca_paper_base_url}/v2/options/contracts",
            {
                "underlying_symbols": symbol,
                "status": "active",
                "expiration_date_gte": start.isoformat(),
                "expiration_date_lte": end.isoformat(),
                "limit": 10000,
            },
        )
        contract_map = {str(c.get("symbol")): c for c in (contracts_data or {}).get("option_contracts", [])}  # type: ignore[union-attr]

        items: list[dict] = []
        token: str | None = None
        for _ in range(5):
            params = {"feed": self.s.alpaca_options_feed, "limit": 1000}
            if token:
                params["page_token"] = token
            data = await self._get(f"{self.s.alpaca_data_base_url}/v1beta1/options/snapshots/{symbol}", params)
            snapshots = (data or {}).get("snapshots", {})  # type: ignore[union-attr]
            for option_symbol, snap in snapshots.items():
                meta = contract_map.get(option_symbol)
                if not meta:
                    continue
                row = dict(snap or {})
                row["symbol"] = option_symbol
                row["details"] = meta
                items.append(row)
            token = (data or {}).get("next_page_token")  # type: ignore[union-attr]
            if not token:
                break
        return items

    async def submit_option_order(self, *, symbol: str, qty: int, limit_price: float, client_order_id: str) -> dict:
        if self.s.alpaca_cli_required_for_execution and not shutil.which(self.s.alpaca_cli_path):
            raise RuntimeError("Alpaca CLI not found. Install alpacahq/cli or set ALPACA_CLI_PATH.")
        payload = {
            "symbol": symbol,
            "qty": str(int(qty)),
            "side": "buy",
            "type": "limit",
            "limit_price": f"{limit_price:.2f}",
            "time_in_force": "day",
            "position_intent": "buy_to_open",
            "client_order_id": client_order_id,
        }
        env = os.environ.copy()
        env["ALPACA_API_KEY"] = self.s.alpaca_api_key
        env["ALPACA_SECRET_KEY"] = self.s.alpaca_secret_key
        env.pop("ALPACA_LIVE_TRADE", None)  # Paper is the CLI default.
        proc = await asyncio.create_subprocess_exec(
            self.s.alpaca_cli_path, "api", "POST", "/v2/orders", "--quiet",
            stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE, env=env,
        )
        stdout, stderr = await proc.communicate(json.dumps(payload).encode())
        if proc.returncode != 0:
            raise RuntimeError(stderr.decode().strip() or "Alpaca CLI order submission failed")
        result = json.loads(stdout.decode())
        result["transport"] = "alpaca-cli"
        return result


def _parse_occ(symbol: str) -> dict:
    # OCC format: ROOT + YYMMDD + C/P + strike*1000 (8 digits). Root length varies.
    try:
        suffix = symbol[-15:]
        root = symbol[:-15]
        yymmdd = suffix[:6]
        cp = suffix[6]
        strike = int(suffix[7:]) / 1000
        year = 2000 + int(yymmdd[:2])
        expiration = f"{year:04d}-{yymmdd[2:4]}-{yymmdd[4:6]}"
        return {"underlying": root, "expiration": expiration, "option_type": "call" if cp == "C" else "put", "strike": strike}
    except Exception:
        return {}
