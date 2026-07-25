# Development and release targets.
#
# On Windows these run under Git Bash (the venv lives in .venv/Scripts).
# PY is resolved to whichever layout exists so the same targets work on both.

PY := $(shell if [ -x .venv/Scripts/python.exe ]; then echo .venv/Scripts/python.exe; \
              elif [ -x .venv/bin/python ]; then echo .venv/bin/python; \
              else echo python; fi)

.PHONY: help install install-hooks lint test release-check release-check-private \
        canary-registry quickstart verify-banks

help:
	@echo "install              editable install with dev extras"
	@echo "install-hooks        point core.hooksPath at scripts/hooks"
	@echo "lint                 ruff check"
	@echo "test                 pytest"
	@echo "verify-banks         verify every bank against its sealed manifest"
	@echo "release-check        strict pre-publication gate (use on the candidate and in CI)"
	@echo "release-check-private same checks, sealed-bank hits demoted to warnings"
	@echo "canary-registry      regenerate the PRIVATE .canary-registry (private tree only)"
	@echo "quickstart           run the demo bank end to end against a local endpoint"

install:
	$(PY) -m pip install -e ".[dev]"

install-hooks:
	sh scripts/hooks/install.sh

lint:
	$(PY) -m ruff check src tests scripts

test:
	$(PY) -m pytest -q

verify-banks:
	$(PY) scripts/release_check.py --root . --profile private

# The gate that must be green before anything is published. Runs lint, the full
# test suite, and the leak/secrets scan, and exits nonzero on any finding.
release-check: lint test
	$(PY) scripts/release_check.py --root . --profile candidate

release-check-private: lint test
	$(PY) scripts/release_check.py --root . --profile private

canary-registry:
	$(PY) -m benchrun.cli release write-canary-registry --root .

quickstart:
	$(PY) -m benchrun.cli quickstart --bank banks/demo
