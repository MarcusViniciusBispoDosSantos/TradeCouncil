.PHONY: run test
run:
	python -m uvicorn app.main:app --app-dir backend --reload --port 8000

test:
	PYTHONPATH=backend pytest -q backend/tests
