.PHONY: install test trainer trainer-v2

VENV = .venv
PY = $(VENV)/bin/python

install:
	python3 -m venv $(VENV)
	$(PY) -m pip install -q -e ".[dev]"

test:
	$(PY) -m pytest -v

trainer:
	$(PY) -m plo.trainer

trainer-v2:
	$(PY) -m plo.trainer --data data/trainer-baseline-v2.npz
