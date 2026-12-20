"""A report's parameters: the notebook's defaults, then what the report's registry entry changes.

The notebook's single code cell tagged ``parameters`` holds every default, as literal assignments. A report in
``config/reports.toml`` lists only the parameters it changes (a variant of a report is another report that shares the
notebook). Precedence: the notebook's defaults, then the report's ``parameters``, then overrides given by the caller
(the guide's publication). A name given at any level that the notebook does not have is an error naming the level.

The names a run supplies itself (`RESERVED`) are not parameters of a report and cannot be configured.

Adapted from the template's ``notebook_parameters`` and ``effective_parameters`` (config.py in
DataNotebookTemplate at 4277dc9); FlockData's run-supplied names are INPUT_DIR, OUTPUT_DIR and TEMPLATE_NOTEBOOK_PATH.
"""
from __future__ import annotations

import ast
from pathlib import Path
from typing import Any

import jupytext

RESERVED = frozenset({"INPUT_DIR", "OUTPUT_DIR", "TEMPLATE_NOTEBOOK_PATH"})


def notebook_parameters(source: Path) -> dict[str, Any]:
    """The literal defaults in the notebook's ``parameters`` cell (all of its names, run-supplied ones included)."""
    notebook = jupytext.read(source)
    cells = [cell for cell in notebook.cells if "parameters" in cell.get("metadata", {}).get("tags", [])]
    if len(cells) != 1 or cells[0].cell_type != "code":
        raise ValueError("The notebook must have exactly one code cell tagged 'parameters'")
    values = {}
    for statement in ast.parse(cells[0].source).body:
        if not isinstance(statement, ast.Assign) or len(statement.targets) != 1 \
                or not isinstance(statement.targets[0], ast.Name):
            raise ValueError("The notebook's parameters cell may contain only literal assignments")
        try:
            values[statement.targets[0].id] = ast.literal_eval(statement.value)
        except (ValueError, TypeError) as error:
            raise ValueError(f"The notebook's default for {statement.targets[0].id} must be a literal") from error
    return values


def effective_parameters(source: Path, report_id: str, parameters: dict[str, Any],
                         overrides: dict[str, Any] | None = None) -> dict[str, Any]:
    """What a run of the report uses: the notebook's defaults (without the run-supplied names), the report's
    ``parameters`` and ``overrides``. A name that is not one of the notebook's is an error naming its level."""
    defaults = {name: value for name, value in notebook_parameters(source).items() if name not in RESERVED}
    for level, values in (("The report's parameters", parameters), ("Overrides", overrides or {})):
        if unknown := sorted(set(values) - set(defaults)):
            raise ValueError(f"{level} for {report_id} name parameters the notebook does not have "
                             f"(or the run supplies): {', '.join(unknown)}")
    return {**defaults, **parameters, **(overrides or {})}
