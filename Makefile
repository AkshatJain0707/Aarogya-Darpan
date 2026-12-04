.PHONY: setup seed load-faers chaos forecast test dev

setup:
	python -m pip install duckdb fastapi uvicorn pytest httpx PyYAML
	python scripts/setup_db.py

seed:
	python -m generator.cli --seed $(SEED)

load-faers:
	python -m loaders.openfda

chaos:
	python -m generator.chaos --seed $(SEED)

forecast:
	python -m models.forecast.accrual --seed $(SEED)

triage:
	python -m models.recommenders.triage --seed $(SEED)

test:
	python -m pytest

dev:
	python -m uvicorn api.main:app --reload

