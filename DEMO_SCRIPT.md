# 90-second live demo script

**0:00–0:15 — Problem**
"Most trading-agent demos give the language model too much power and burn tokens scanning noise. TradeCouncil does the opposite: code screens first, AI debates only the strongest ideas, and code owns risk."

**0:15–0:35 — Run cycle**
Click **Run agent cycle** on SPY, QQQ, NVDA, AAPL and TSLA. Point out that only the top two quantitative candidates are sent to Featherless.

**0:35–0:55 — Debate**
Select the best symbol. Show the Bull Analyst, Bear Analyst and CIO Judge. Explain that Bull and Bear run in parallel and the CIO can abstain.

**0:55–1:12 — Option selection and risk**
Show the chosen contract. Explain DTE, delta, spread and open-interest filters. Then show the Risk Sentinel: confidence floor, defined maximum premium loss, drawdown circuit breaker and max concurrent option positions.

**1:12–1:30 — Execution + audit**
Click **Execute paper decision**. In safe mode it previews the exact order. With competition execution enabled, the order goes through the official Alpaca CLI to the paper account with an idempotent client order ID. Close on the journal and Featherless token counters.
