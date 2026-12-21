"""Novi report identity and the contracts for its templates, parameters and report files."""
import ast
from pathlib import Path
import re

REPORT_ID = 'novi-analysis'
REPORT_STEM = 'Novi_Flock_Analysis'
PRESENTATION_FILENAME = 'flock_council_highlights.pptx'
OUTPUT_KEY = 'flock_report_v1'
PARAMETERS = ('INCLUDE_COMMENTARY', 'REPRODUCE_PUBLICATION', 'INPUT_DIR', 'OUTPUT_DIR', 'TEMPLATE_NOTEBOOK_PATH')
TEMPLATES = (
    'executive-summary', 'novi-flock-usage-intro', 'comparison-share-note',
    'agency-geography-summary', 'agency-state-summary',
    'novi-immigration-summary', 'ij-risks-summary', 'documentation-requirements',
    'novi-safeguards-commentary', 'sharing-access-overview', 'share-approval-settings',
    'misuse-sharing-summary', '287g-network-context', 'external-agency-commentary',
    'conclusion-and-asks',
)
BLOG_TEMPLATES = ('flock-blog-post',)
ALL_TEMPLATES = (*TEMPLATES, *BLOG_TEMPLATES)
COMMENTARY_TEMPLATES = {'novi-safeguards-commentary', 'external-agency-commentary', 'conclusion-and-asks'}
# Figures and tables are not listed here: each is written where the notebook renders it (a figure or table cell, or
# the notebook's export of its analytical tables), and the sealed manifest records every file the run wrote.
REPORT_FILES = (
    f'{REPORT_STEM}.md', f'{REPORT_STEM}.docx', PRESENTATION_FILENAME,
    'SCHEMAS.md',
)  # the files every run of the report writes whatever its contents
# The manifest is written last, when the run seals its exports, so only a sealed folder has it.
SEALED_ARTIFACTS = (*REPORT_FILES, 'manifest.json')


def safe_name(name: str) -> str:
    if not re.fullmatch(r'[a-z0-9][a-z0-9_-]*', name):
        raise ValueError(f'Invalid report output name: {name!r}')
    return name


def validate_artifacts(directory: Path, *, sealed: bool = False) -> None:
    """Require the report's own files; with `sealed`, also the manifest a run writes last."""
    missing = [name for name in (SEALED_ARTIFACTS if sealed else REPORT_FILES)
               if not (directory / name).is_file() or not (directory / name).stat().st_size]
    if missing:
        raise ValueError(f'Missing or empty required report artifacts: {missing}')


def validate_templates(notebook, *, include_blog=False) -> None:
    seen: set[str] = set()
    for cell in notebook.cells:
        names = [tag.split(':', 1)[1] for tag in cell.metadata.get('tags', [])
                 if tag.startswith('markdown-template:')]
        if not names:
            continue
        if cell.cell_type != 'markdown' or len(names) != 1 or names[0] in seen:
            raise ValueError('Markdown template tags must be unique and belong to Markdown cells')
        if 'report_internal' in cell.metadata.get('tags', []):
            raise ValueError(f'Required report template is internal: {names[0]}')
        seen.add(names[0])
    expected = set(ALL_TEMPLATES if include_blog else TEMPLATES)
    if seen != expected:
        raise ValueError(f'Template inventory differs: missing={expected-seen}, unexpected={seen-expected}')


def validate_parameters(notebook) -> None:
    cells = [cell for cell in notebook.cells if 'parameters' in cell.metadata.get('tags', [])]
    if len(cells) != 1:
        raise ValueError('Require one parameters cell')
    names = []
    for node in ast.parse(cells[0].source).body:
        if not isinstance(node, ast.Assign) or len(node.targets) != 1 or not isinstance(node.targets[0], ast.Name):
            raise ValueError('Parameters must be independent literal defaults')
        ast.literal_eval(node.value)
        names.append(node.targets[0].id)
    if tuple(names) != PARAMETERS:
        raise ValueError('Parameter names/order differ from the report contract')
