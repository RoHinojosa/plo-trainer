.PHONY: install test trainer

VENV = .venv
PY = $(VENV)/bin/python

install:
	python3 -m venv $(VENV)
	$(PY) -m pip install -q -e ".[dev]"

test:
	$(PY) -m pytest -v

trainer:
	$(PY) -m plo.trainer
