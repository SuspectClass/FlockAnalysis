"""What a report notebook declares about itself, and the checks that hold it to that.

Nothing about a particular report lives here. The notebook carries it:

* a cell tagged ``report-declaration`` of literal assignments: ``REPORT_STEM`` (the name of its ``.md``, ``.docx`` and
  image folder), ``EXTRA_REPORT_FILES`` (files it writes besides those and ``SCHEMAS.md``), and ``REQUIRED_OUTPUTS`` and
  ``OPTIONAL_OUTPUTS`` (named ``report_markdown`` outputs that no template cell stands behind);
* Markdown cells tagged ``markdown-template:<name>``, each name unique. A template cell is a required report output unless
  it is also tagged ``optional``; one also tagged ``commentary`` is left out of the report that omits commentary; one
  also tagged ``report_internal`` is notebook-only prose (the blog post) and never an output;
* a ``parameters`` cell that includes the names a run supplies and the ones the report's modes use.
"""
import ast
from dataclasses import dataclass
from pathlib import Path
import re

OUTPUT_KEY = 'flock_report_v1'
REQUIRED_PARAMETERS = frozenset({'INCLUDE_COMMENTARY', 'REPRODUCE_PUBLICATION', 'INPUT_DIR', 'OUTPUT_DIR', 'TEMPLATE_NOTEBOOK_PATH'})
DECLARATION_TAG = 'report-declaration'
LIBRARY_FILES = ('SCHEMAS.md',)  # written by the library for every report
# Figures and tables are not listed anywhere: each is written where the notebook renders it (a figure or table cell, or
# the notebook's export of its analytical tables), and the sealed manifest records every file the run wrote.


@dataclass(frozen=True)
class Declaration:
    stem: str
    extra_files: tuple[str, ...] = ()
    required_outputs: tuple[str, ...] = ()
    optional_outputs: tuple[str, ...] = ()

    @property
    def report_files(self) -> tuple[str, ...]:
        """The files every run of the report writes whatever its contents."""
        return (f'{self.stem}.md', f'{self.stem}.docx', *self.extra_files, *LIBRARY_FILES)

    @property
    def sealed_artifacts(self) -> tuple[str, ...]:
        """The report files plus the manifest, which is written last, when the run seals its exports."""
        return (*self.report_files, 'manifest.json')


def safe_name(name: str) -> str:
    if not re.fullmatch(r'[a-z0-9][a-z0-9_-]*', name):
        raise ValueError(f'Invalid report output name: {name!r}')
    return name


def _tags(cell) -> list[str]:  # nbformat cells are attribute dicts
    return list(cell.metadata.get('tags', []))


def read_declaration(notebook) -> Declaration:
    """The notebook's declaration cell, read without running it (literal assignments only)."""
    cells = [cell for cell in notebook.cells if DECLARATION_TAG in _tags(cell)]
    if len(cells) != 1 or cells[0].cell_type != 'code':
        raise ValueError(f'The notebook must have exactly one code cell tagged {DECLARATION_TAG!r}')
    values = {}
    for statement in ast.parse(cells[0].source).body:
        if not isinstance(statement, ast.Assign) or len(statement.targets) != 1 \
                or not isinstance(statement.targets[0], ast.Name):
            raise ValueError('The declaration cell may contain only literal assignments')
        try:
            values[statement.targets[0].id] = ast.literal_eval(statement.value)
        except (ValueError, TypeError) as error:
            raise ValueError(f'{statement.targets[0].id} in the declaration cell must be a literal') from error
    known = {'REPORT_STEM', 'EXTRA_REPORT_FILES', 'REQUIRED_OUTPUTS', 'OPTIONAL_OUTPUTS'}
    if unknown := sorted(set(values) - known):
        raise ValueError(f'Unknown names in the declaration cell: {unknown}')
    stem = values.get('REPORT_STEM')
    if not isinstance(stem, str) or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]*', stem):
        raise ValueError('The declaration cell must set REPORT_STEM to a plain file name')
    lists = {name: tuple(values.get(name, ())) for name in ('EXTRA_REPORT_FILES', 'REQUIRED_OUTPUTS', 'OPTIONAL_OUTPUTS')}
    for name in lists['REQUIRED_OUTPUTS'] + lists['OPTIONAL_OUTPUTS']:
        safe_name(name)
    return Declaration(stem, lists['EXTRA_REPORT_FILES'], lists['REQUIRED_OUTPUTS'], lists['OPTIONAL_OUTPUTS'])


def read_declaration_file(source: Path) -> Declaration:
    import jupytext
    return read_declaration(jupytext.read(source))


def template_cells(notebook) -> dict[str, set[str]]:
    """Each template's name with the other tags on its cell. Names must be unique and on Markdown cells."""
    found: dict[str, set[str]] = {}
    for cell in notebook.cells:
        names = [tag.split(':', 1)[1] for tag in _tags(cell) if tag.startswith('markdown-template:')]
        if not names:
            continue
        if cell.cell_type != 'markdown' or len(names) != 1 or names[0] in found:
            raise ValueError('Markdown template tags must be unique and belong to Markdown cells')
        found[names[0]] = {tag for tag in _tags(cell) if not tag.startswith('markdown-template:')}
    return found


def validate_templates(notebook) -> dict[str, set[str]]:
    """Check the template cells and return them (name -> its other tags)."""
    return template_cells(notebook)


def required_markdown(notebook, declaration: Declaration, *, with_commentary: bool) -> tuple[set[str], set[str]]:
    """The named Markdown outputs a report must contain and those it may, apart from the executive summary."""
    required = set(declaration.required_outputs)
    allowed = set(declaration.optional_outputs)
    for name, tags in template_cells(notebook).items():
        if 'report_internal' in tags or name == 'executive-summary':
            continue
        if 'optional' in tags:
            allowed.add(name)
        elif 'commentary' in tags and not with_commentary:
            continue  # the report without commentary has no such output at all
        else:
            required.add(name)
    return required, allowed | required


def validate_artifacts(directory: Path, declaration: Declaration, *, sealed: bool = False) -> None:
    """Require the report's own files; with `sealed`, also the manifest a run writes last."""
    missing = [name for name in (declaration.sealed_artifacts if sealed else declaration.report_files)
               if not (directory / name).is_file() or not (directory / name).stat().st_size]
    if missing:
        raise ValueError(f'Missing or empty required report artifacts: {missing}')


def validate_parameters(notebook) -> None:
    cells = [cell for cell in notebook.cells if 'parameters' in _tags(cell)]
    if len(cells) != 1:
        raise ValueError('Require one parameters cell')
    names = set()
    for node in ast.parse(cells[0].source).body:
        if not isinstance(node, ast.Assign) or len(node.targets) != 1 or not isinstance(node.targets[0], ast.Name):
            raise ValueError('Parameters must be independent literal defaults')
        ast.literal_eval(node.value)
        names.add(node.targets[0].id)
    if missing := sorted(REQUIRED_PARAMETERS - names):
        raise ValueError(f'The parameters cell lacks required names: {missing}')
