POETRY := poetry
PYTHON := .venv/bin/python
KERNEL_NAME := flockdata

.PHONY: setup test integration misuse-workflow prepare-article-review import-article-review materialize sync notebook execute export verify versions baseline

setup:
	POETRY_VIRTUALENVS_IN_PROJECT=true $(POETRY) sync
	$(POETRY) run python -m ipykernel install --sys-prefix --name $(KERNEL_NAME) --display-name "Python (FlockData)"

test:
	$(POETRY) run python -m pytest

lint:
	$(POETRY) run python scripts/lint.py

typecheck:
	$(POETRY) run mypy

integration:
	FLOCK_RUN_NOTEBOOK_INTEGRATION=1 $(POETRY) run python -m pytest -m integration

misuse-workflow:
	$(POETRY) run python scripts/misuse_workflow.py all

prepare-article-review:
	$(POETRY) run python scripts/misuse_workflow.py prepare-article-review $(if $(INPUT),--input "$(INPUT)") $(if $(REVIEW_NAME),--review-name "$(REVIEW_NAME)")

import-article-review:
	@test -n "$(FILE)" || (echo "Set FILE to the CSV exported from the review page"; exit 2)
	$(POETRY) run python scripts/misuse_workflow.py import-article-review "$(FILE)" $(if $(INPUT),--input "$(INPUT)") $(if $(REVIEW_NAME),--review-name "$(REVIEW_NAME)") $(if $(filter 1 true yes,$(MERGE_INPUT)),--merge-input)

materialize:
	@test -f novi_flock_data_analysis.ipynb || $(POETRY) run jupytext --to ipynb --output novi_flock_data_analysis.ipynb novi_flock_data_analysis.py

sync:
	$(POETRY) run jupytext --sync novi_flock_data_analysis.py

notebook: materialize
	$(POETRY) run jupyter lab novi_flock_data_analysis.ipynb

execute: materialize sync
	$(POETRY) run jupyter nbconvert --to notebook --execute --inplace novi_flock_data_analysis.ipynb --ExecutePreprocessor.timeout=300

export:
	$(POETRY) run python scripts/export_report.py

verify:
	$(PYTHON) scripts/verify_project_setup.py

versions:
	$(POETRY) --version
	$(POETRY) run python --version
	$(POETRY) run python -m jupyter --version
	$(POETRY) run jupytext --version
	@if command -v pandoc >/dev/null 2>&1; then pandoc --version | head -n 1; else echo "Pandoc: not installed (required for DOCX export)"; fi

# Forward CLI options and paths with ARGS, for example: make baseline ARGS="--html"
baseline:
	$(POETRY) run notebook-baseline repeat $(ARGS)

# Flock misuse research sequential workflow
research-batch:
	$(PYTHON) scripts/flock_research_pipeline.py run $(if $(BATCH),--batch "$(BATCH)") $(if $(SIZE),--size $(SIZE)) $(if $(DELAY),--delay $(DELAY)) $(if $(LIMIT),--limit $(LIMIT))

research-status:
	$(PYTHON) scripts/flock_research_batch.py status
