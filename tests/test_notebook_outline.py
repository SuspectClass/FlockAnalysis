"""Mechanical rules for how a report notebook is organized, so a clone for another city stays tidy.

The rules are about structure, not wording: heading levels, template cells and their display cells, Markdown that
needs variables, and spelled-out locality names in text a clone should not have to edit.
"""
import re
from pathlib import Path

import jupytext
import pytest

CODE_DIR = Path(__file__).resolve().parent.parent
NOTEBOOKS = sorted(CODE_DIR.glob('*_flock_data_analysis.py'))
HEADING = re.compile(r'^(#{1,6}) \S', re.MULTILINE)
PLACEHOLDER = re.compile(r'(?<!\{)\{[A-Za-z_][^{}\n]*\}(?!\})')
LINK_TARGET = re.compile(r'\]\([^)]*\)|https?://\S+')
TEMPLATE_TAG = re.compile(r'^markdown-template:(.+)$')


def tags(cell):
    return list(cell.metadata.get('tags', []))


def template_name(cell):
    for tag in tags(cell):
        match = TEMPLATE_TAG.match(tag)
        if match:
            return match.group(1)
    return None


def markdown_cells(notebook):
    return [cell for cell in notebook.cells if cell.cell_type == 'markdown' and cell.source.strip()]


def report_cells(notebook):
    """The Markdown cells that appear in the report: not internal, and not only in the guide."""
    return [cell for cell in markdown_cells(notebook)
            if 'report_internal' not in tags(cell)
            and ('data-methods-guide' not in tags(cell) or template_name(cell))]


def guide_cells(notebook):
    return [cell for cell in markdown_cells(notebook) if 'data-methods-guide' in tags(cell)]


def headings(cells):
    found = []
    for cell in cells:
        for line in cell.source.splitlines():
            match = HEADING.match(line)
            if match:
                found.append((len(match.group(1)), line))
    return found


def setting(notebook, name):
    for cell in notebook.cells:
        match = re.search(rf"^{name} = '([^']+)'", cell.source, re.MULTILINE)
        if match:
            return match.group(1)
    return None


@pytest.fixture(params=NOTEBOOKS, ids=[path.stem for path in NOTEBOOKS])
def notebook(request):
    return jupytext.read(str(request.param))


def test_there_are_notebooks_to_check():
    assert NOTEBOOKS


@pytest.mark.parametrize('which', [report_cells, guide_cells], ids=['report', 'guide'])
def test_a_document_starts_with_a_title_block_not_a_heading(notebook, which):
    first = which(notebook)[0].source.splitlines()[0]
    assert first.startswith('% '), f'The first line should be a Pandoc title block ("% Title"), not {first!r}'


@pytest.mark.parametrize('which', [report_cells, guide_cells], ids=['report', 'guide'])
def test_heading_levels_do_not_skip(notebook, which):
    previous = 0
    for level, line in headings(which(notebook)):
        assert level <= previous + 1, f'Heading level jumps from {previous} to {level}: {line!r}'
        previous = level


def test_a_heading_in_both_the_report_and_the_guide_has_the_same_level(notebook):
    def levels(cells):
        return {line.lstrip('# ').strip(): level for level, line in headings(cells)}
    in_report, in_guide = levels(report_cells(notebook)), levels(guide_cells(notebook))
    different = {text: (in_report[text], in_guide[text]) for text in in_report.keys() & in_guide.keys()
                 if in_report[text] != in_guide[text]}
    assert not different, f'Headings with different levels in the report and the guide: {different}'


def test_the_guides_headings_are_not_numbered(notebook):
    numbered = [line for _, line in headings(guide_cells(notebook)) if re.match(r'#+ \d+\.? ', line)]
    assert not numbered, f'Refer to a guide section by its title, not its number: {numbered}'


def test_every_template_cell_has_one_display_call_and_the_reverse(notebook):
    templates = [name for name in map(template_name, notebook.cells) if name]
    code = '\n'.join(cell.source for cell in notebook.cells if cell.cell_type == 'code')
    displayed = re.findall(r"notebook_markdown_template\(\s*'([^']+)'", code)
    assert len(templates) == len(set(templates)), 'Two template cells share a name'
    # The executive summary is rendered once, in finalization; every other template is rendered by its own call.
    missing = [name for name in templates if name not in displayed]
    unknown = [name for name in set(displayed) if name not in templates]
    assert not missing, f'Template cells with no display call: {missing}'
    assert not unknown, f'Display calls with no template cell: {unknown}'
    repeated = sorted({name for name in displayed if displayed.count(name) > 1})
    assert not repeated, f'Templates displayed more than once: {repeated}'


def test_plain_markdown_has_no_placeholders(notebook):
    plain = [cell for cell in markdown_cells(notebook)
             if not template_name(cell) and 'data-methods-guide' not in tags(cell)]
    for cell in plain:
        found = PLACEHOLDER.findall(LINK_TARGET.sub('', cell.source))
        assert not found, f'A plain Markdown cell has placeholders that would print literally: {found} in {cell.source[:60]!r}'


def test_report_text_does_not_spell_out_the_locality(notebook):
    names = [setting(notebook, name) for name in ('LOCALITY_NAME', 'HOME_COUNTY', 'HOME_STATE')]
    names = [name for name in names if name]
    assert names, 'The notebook does not set LOCALITY_NAME'
    for cell in report_cells(notebook):
        if 'per-city' in tags(cell):
            continue
        text = LINK_TARGET.sub('', cell.source)
        for name in names:
            assert name not in text, f'{name!r} is spelled out in report text outside a per-city cell: {cell.source[:70]!r}'
