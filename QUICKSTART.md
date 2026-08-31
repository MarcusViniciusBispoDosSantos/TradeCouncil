# 10-minute demo checklist

1. `copy .env.example .env` (Windows) or `cp .env.example .env`.
2. Keep `DEMO_MODE=true` and `ALLOW_ORDER_EXECUTION=false`.
3. Create a venv and install `backend/requirements.txt`.
4. Run `python -m uvicorn app.main:app --app-dir backend --reload --port 8000`.
5. Open `http://127.0.0.1:8000`.
6. Click **Run agent cycle**. Demo mode needs no keys.
7. Add `FEATHERLESS_API_KEY` and restart. Run the cycle again; agent cards should say `Featherless`.
8. Add Alpaca paper keys and set `DEMO_MODE=false`; keep execution false.
9. Install Alpaca CLI and verify `alpaca version`.
10. Only for the competition paper account, enable `ALLOW_ORDER_EXECUTION=true` when ready.
