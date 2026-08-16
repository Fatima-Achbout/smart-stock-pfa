.PHONY: install test lint audit eval seed run dashboard notebooks

install:
	pip install -e ".[dev]"

test:
	pytest tests/ -q --cov=app/domain --cov=app/application --cov-report=term-missing

lint:
	ruff check app tests scripts
	mypy app
	bandit -r app -q

audit:
	pip-audit --strict

eval:
	python scripts/run_evaluation.py

seed:
	python scripts/seed.py

run:
	uvicorn app.api.main:app --host 0.0.0.0 --port 8000

dashboard:
	streamlit run app/dashboard/app.py

notebooks:
	python scripts/make_notebooks.py
