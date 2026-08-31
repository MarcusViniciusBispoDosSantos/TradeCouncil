# TradeCouncil Options

A credit-aware, explainable multi-agent options trading project for the **Alpaca AI Trading Agents Hackathon (Aug 28–Sep 4, 2026)**.

**Core idea:** do not pay an LLM to scan every tick. Python screens a small liquid universe first. Only the strongest candidates reach a Featherless **Bull Analyst**, **Bear Analyst**, and **CIO Judge**. The AI can choose direction, but it cannot invent contracts or bypass deterministic risk limits. A deterministic selector chooses a liquid call/put contract, and a risk sentinel decides whether an Alpaca paper order is allowed.

## What is included

- FastAPI backend + zero-build web dashboard (no Node/npm required)
- Local technical screening: SMA, RSI, momentum, volatility, regime score
- Featherless AI integration using the OpenAI-compatible `/v1/chat/completions` API
- Parallel Bull/Bear adversarial agents + CIO judge
- Credit guards for a $25 coupon: top-N candidate screening and short completion caps
- Alpaca stock bars, news and option-chain integration
- Free `indicative` option feed by default
- Long-call / long-put contract selection using DTE, delta, bid/ask spread and open interest
- Deterministic confidence, drawdown, max-loss, concurrency and liquidity gates
- Official **Alpaca CLI** for paper order submission (live mode)
- Idempotent client order IDs
- Audit journal
- Credential-free deterministic demo mode
- Tests and PowerPoint-friendly demo scenes

## 1) Run the project with zero keys

Python 3.10+ is required.

```bash
cd tradecouncil-options
python -m venv .venv
```

Windows PowerShell:

```powershell
.venv\Scripts\Activate.ps1
pip install -r backend\requirements.txt
Copy-Item .env.example .env
python -m uvicorn app.main:app --app-dir backend --reload --port 8000
```

macOS/Linux:

```bash
source .venv/bin/activate
pip install -r backend/requirements.txt
cp .env.example .env
python -m uvicorn app.main:app --app-dir backend --reload --port 8000
```

Open **http://127.0.0.1:8000**.

The default `.env` is safe:

```env
DEMO_MODE=true
ALLOW_ORDER_EXECUTION=false
```

## 2) Turn on Featherless AI

Add your coupon/API key:

```env
FEATHERLESS_API_KEY=YOUR_KEY
FEATHERLESS_ANALYST_MODEL=Qwen/Qwen2.5-7B-Instruct
FEATHERLESS_CIO_MODEL=Qwen/Qwen2.5-7B-Instruct
```

Restart the backend. The UI badge changes from `deterministic-demo` to `featherless`.

For your $25 credit balance, leave these guards in place until the demo is stable:

```env
AI_MAX_CANDIDATES_PER_CYCLE=2
AI_MAX_CALLS_PER_CYCLE=6
FEATHERLESS_MAX_ANALYST_TOKENS=180
FEATHERLESS_MAX_CIO_TOKENS=180
```

A full candidate normally consumes 3 calls: Bull + Bear + CIO. The dashboard records actual token counts returned by Featherless. It intentionally does not guess USD spend because cost depends on the chosen model and input/output token pricing.

## 3) Connect the Alpaca competition paper account

Use a **fresh competition paper account with $100,000 starting balance**, per the hackathon requirements. Put its keys in `.env`:

```env
DEMO_MODE=false
ALPACA_API_KEY=YOUR_PAPER_KEY
ALPACA_SECRET_KEY=YOUR_PAPER_SECRET
ALLOW_ORDER_EXECUTION=false
```

Keep execution disabled while testing. The app will use Alpaca data but only preview approved orders.

The Basic data plan supports the free **indicative options feed**, so the starter uses:

```env
ALPACA_OPTIONS_FEED=indicative
```

## 4) Install the official Alpaca CLI

The hackathon requires Alpaca Trading API plus Alpaca MCP or CLI. This project uses the CLI for execution.

Official installation with Go:

```bash
go install github.com/alpacahq/cli/cmd/alpaca@latest
alpaca version
alpaca doctor
```

Paper API keys can be supplied through the same `.env` values. Paper is the CLI default.

When you are ready to submit **paper** orders:

```env
ALLOW_ORDER_EXECUTION=true
```

The execution path is:

```text
Risk approved
  -> Python builds bounded option order
  -> `alpaca api POST /v2/orders --quiet`
  -> Alpaca paper account
```

## Architecture

```text
Alpaca stock/news data
        |
        v
Local quantitative screen  -- no Featherless credits
        |
   top 1-2 symbols
        |
   +----+----+
   |         |
   v         v
Bull AI    Bear AI          <- Featherless, parallel
   \         /
    \       /
     v     v
     CIO Judge              <- Featherless
        |
  CALL / PUT / NO_TRADE
        |
        v
Deterministic option selector
DTE + delta + spread + OI
        |
        v
Deterministic Risk Sentinel
confidence + max loss + drawdown + position cap
        |
    APPROVE/VETO
        |
        v
Official Alpaca CLI
        |
        v
Alpaca paper option order
```

## Important files to modify

- `backend/app/agents/quant.py` — change the local signal
- `backend/app/agents/debate.py` — Bull/Bear prompts
- `backend/app/agents/cio.py` — CIO prompt and decision policy
- `backend/app/agents/options_selector.py` — DTE/delta/liquidity scoring
- `backend/app/agents/risk.py` — hard safety rules
- `backend/app/brokers/alpaca.py` — Alpaca integration and CLI execution
- `frontend/app.js` / `frontend/styles.css` — dashboard
- `.env` — all thresholds/models without code edits

## API

- `GET /health`
- `GET /api/account`
- `GET /api/positions`
- `GET /api/usage`
- `GET /api/journal`
- `POST /api/run-cycle` `{ "symbols": ["SPY","QQQ","NVDA"] }`
- `POST /api/analyze` `{ "symbol": "NVDA" }`
- `POST /api/execute` `{ "symbol": "NVDA" }`

Swagger: **http://127.0.0.1:8000/docs**

## Safety

This is paper-trading hackathon software, not investment advice. Options can expire worthless and can involve substantial risk. Do not point the project at a live account. The included code deliberately removes `ALPACA_LIVE_TRADE` before invoking the Alpaca CLI.
