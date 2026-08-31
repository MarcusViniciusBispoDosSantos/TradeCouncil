from __future__ import annotations

from pathlib import Path
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from .config import get_settings
from .brokers.factory import create_broker
from .agents.orchestrator import TradeCouncil
from .models import AnalyzeRequest, ExecuteRequest, RunCycleRequest
from .services.usage import usage_tracker
from .storage.journal import journal

settings = get_settings()
broker = create_broker(settings)
council = TradeCouncil(broker, settings)

ROOT = Path(__file__).resolve().parents[2]
FRONTEND = ROOT / "frontend"

app = FastAPI(title="TradeCouncil Options API", version="2.0.0", description="Credit-aware Featherless multi-agent options trading system for Alpaca paper trading.")
app.mount("/assets", StaticFiles(directory=FRONTEND), name="assets")


@app.get("/")
async def home():
    return FileResponse(FRONTEND / "index.html")


@app.get("/health")
async def health():
    return {
        "ok": True,
        "demo_mode": settings.demo_mode,
        "paper_only": True,
        "execution_enabled": settings.allow_order_execution,
        "llm_provider": settings.llm_provider,
        "analyst_model": settings.featherless_analyst_model if settings.llm_enabled else "deterministic rules",
        "cio_model": settings.featherless_cio_model if settings.llm_enabled else "deterministic rules",
        "alpaca_tooling": "official CLI for execution",
    }


@app.get("/api/account")
async def account():
    try:
        return await broker.get_account()
    except Exception as exc:
        raise HTTPException(502, str(exc)) from exc


@app.get("/api/positions")
async def positions():
    try:
        return await broker.get_positions()
    except Exception as exc:
        raise HTTPException(502, str(exc)) from exc


@app.get("/api/usage")
async def usage():
    return {
        **usage_tracker.snapshot(),
        "provider": settings.llm_provider,
        "max_candidates_per_cycle": settings.ai_max_candidates_per_cycle,
        "max_calls_per_cycle": settings.ai_max_calls_per_cycle,
        "max_analyst_tokens": settings.featherless_max_analyst_tokens,
        "max_cio_tokens": settings.featherless_max_cio_tokens,
    }


@app.get("/api/journal")
async def recent_journal(limit: int = 20):
    return {"items": journal.recent(max(1, min(limit, 100)))}


@app.post("/api/run-cycle")
async def run_cycle(request: RunCycleRequest):
    try:
        return await council.run_cycle(request.symbols)
    except Exception as exc:
        raise HTTPException(502, str(exc)) from exc


@app.post("/api/analyze")
async def analyze(request: AnalyzeRequest):
    try:
        return await council.analyze(request.symbol)
    except Exception as exc:
        raise HTTPException(502, str(exc)) from exc


@app.post("/api/execute")
async def execute(request: ExecuteRequest):
    try:
        return await council.execute_cached(request.symbol)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    except Exception as exc:
        raise HTTPException(502, str(exc)) from exc
