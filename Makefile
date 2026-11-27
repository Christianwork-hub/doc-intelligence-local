.PHONY: install api ui lint test
.DEFAULT_GOAL := install

PYTHON ?= python3
VENV := .venv
BIN := $(VENV)/bin

$(BIN)/python:
	$(PYTHON) -m venv $(VENV)

$(VENV)/.installed: pyproject.toml $(BIN)/python
	$(BIN)/python -m pip install -e ".[dev,eval]"
	touch $@

install: $(VENV)/.installed

api: install
	$(BIN)/uvicorn app.api.main:app --reload --host 127.0.0.1 --port 8000

ui: install
	API_URL=http://127.0.0.1:8000 $(BIN)/streamlit run app/ui/streamlit_app.py --server.address 127.0.0.1 --server.port 8501

lint: install
	$(BIN)/ruff check app tests

test: install
	$(BIN)/pytest tests/unit -v
