# Architecture notes

## Why the LLM does not select the exact contract
The LLM only returns `CALL`, `PUT`, or `NO_TRADE`. Exact strikes/expiries are selected by deterministic code from the observed option chain. This prevents hallucinated contracts and keeps model output small.

## Why Bull and Bear are separate
Adversarial agents force the system to surface counter-evidence before the CIO makes a decision. They use the same compact market facts and headlines but different objectives.

## Credit-control policy
Local features run across the entire universe. `AI_MAX_CANDIDATES_PER_CYCLE` bounds how many symbols reach the LLM. Each selected symbol uses two parallel analyst calls and one CIO call. Completion length is capped independently for analysts and CIO.

## Risk authority
The deterministic gate checks confidence, option liquidity, DTE, open interest, account drawdown, option-position count, and a defined-risk premium budget. The AI cannot modify these values at runtime.

## Alpaca tooling
REST is used to obtain market/account data. Approved order submission is delegated through Alpaca's official CLI (`alpaca api POST /v2/orders`), which satisfies the hackathon's CLI/MCP tooling requirement while preserving full request control and JSON output.
