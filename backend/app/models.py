from __future__ import annotations

from typing import Any, Literal
from pydantic import BaseModel, Field, field_validator

Direction = Literal["CALL", "PUT", "NO_TRADE"]
Stance = Literal["BULLISH", "BEARISH", "NEUTRAL"]


class RunCycleRequest(BaseModel):
    symbols: list[str] = Field(default_factory=lambda: ["SPY", "QQQ", "NVDA", "AAPL", "TSLA"], min_length=1, max_length=12)

    @field_validator("symbols")
    @classmethod
    def normalize_symbols(cls, values: list[str]) -> list[str]:
        out: list[str] = []
        for value in values:
            symbol = value.strip().upper().replace("$", "")
            if symbol and symbol not in out:
                out.append(symbol)
        if not out:
            raise ValueError("At least one symbol is required")
        return out


class AnalyzeRequest(BaseModel):
    symbol: str

    @field_validator("symbol")
    @classmethod
    def normalize_symbol(cls, value: str) -> str:
        return value.strip().upper().replace("$", "")


class ExecuteRequest(BaseModel):
    symbol: str

    @field_validator("symbol")
    @classmethod
    def normalize_symbol(cls, value: str) -> str:
        return value.strip().upper().replace("$", "")


class MarketFeatures(BaseModel):
    price: float
    sma_fast: float
    sma_slow: float
    rsi: float
    momentum_pct: float
    volatility_pct: float
    quant_score: float
    regime: str


class AgentOpinion(BaseModel):
    name: str
    stance: Stance
    confidence: float
    summary: str
    evidence: list[str] = []
    provider: str = "deterministic"
    model: str = "rules"


class CIOVerdict(BaseModel):
    direction: Direction
    confidence: float
    thesis: str
    conflict: str = ""
    provider: str = "deterministic"
    model: str = "rules"


class OptionCandidate(BaseModel):
    symbol: str
    underlying: str
    option_type: Literal["call", "put"]
    strike: float
    expiration: str
    dte: int
    bid: float
    ask: float
    mid: float
    spread_pct: float
    delta: float
    gamma: float = 0.0
    theta: float = 0.0
    iv: float = 0.0
    open_interest: int = 0
    volume: int = 0
    selection_score: float = 0.0


class RiskDecision(BaseModel):
    approved: bool
    status: str
    reasons: list[str]
    quantity: int = 0
    limit_price: float = 0.0
    estimated_premium: float = 0.0
    max_loss: float = 0.0
    risk_pct_equity: float = 0.0


class AnalysisResponse(BaseModel):
    symbol: str
    screened: bool = True
    screen_reason: str = ""
    market: MarketFeatures | None = None
    news: list[str] = []
    bull: AgentOpinion | None = None
    bear: AgentOpinion | None = None
    cio: CIOVerdict | None = None
    option: OptionCandidate | None = None
    risk: RiskDecision | None = None
    order: dict[str, Any] | None = None
    timestamp: str


class CycleResponse(BaseModel):
    results: list[AnalysisResponse]
    analyzed_with_ai: list[str]
    screened_out: list[str]
    best_symbol: str | None = None
    usage: dict[str, Any]
