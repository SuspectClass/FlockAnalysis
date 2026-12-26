"""Required report content, filtering, and figure identity failure contracts."""
from copy import deepcopy

from matplotlib.figure import Figure
import nbformat
import pandas as pd
import pytest

from flock.report_contract import (
    OUTPUT_KEY, Declaration, read_declaration, validate_artifacts, validate_parameters, validate_templates,
)
from flock.report_display import ReportDisplay
from flock.report_export import (
    DEFERRED_MARKDOWN_MIME, figure_alt_texts, figure_rows, filter_report_outputs, lay_out_figure_rows,
    validate_report_outputs,
)
from flock.plots import FigureManager

# A report declares its own sections: these stand in for a notebook's template cells and declaration cell.
TEMPLATES = ('executive-summary', 'intro', 'geography', 'state-summary', 'safeguards', 'conclusion')
COMMENTARY_TEMPLATES = {'safeguards', 'conclusion'}
OPTIONAL_TEMPLATES = {'state-summary'}
DECLARATION_SOURCE = '''REPORT_STEM = 'Demo_Report'
EXTRA_REPORT_FILES = ('highlights.pptx',)
REQUIRED_OUTPUTS = ('article-appendix',)
OPTIONAL_OUTPUTS = ('extra-note',)
'''
DECLARATION = Declaration('Demo_Report', ('highlights.pptx',), ('article-appendix',), ('extra-note',))
REPORT_FILES = DECLARATION.report_files
# Figures and tables are written where the notebook renders them, not listed by the contract; these stand in for them.
FIGURE_NAMES = ('novi_daily_activity', 'novi_search_reasons', 'novi_vs_outside_searches', 'sharing_access_timeline')
REPORT_TABLES = ('immigration-agencies', 'home-county-agencies')


def output(kind, name, text='intended'):
    mime = {'markdown': 'text/markdown', 'table': 'text/html', 'figure': 'image/png'}[kind]
    identity = {'kind': kind, 'name': name}
    if kind == 'figure':
        identity['alt'] = f'Alt text for {name}'
    return nbformat.v4.new_output('display_data', data={mime: text}, metadata={OUTPUT_KEY: identity})


def report_notebook(commentary=True):
    cells = [nbformat.v4.new_code_cell(DECLARATION_SOURCE, metadata={'tags': ['report-declaration', 'report_internal']})]
    cells += [nbformat.v4.new_markdown_cell('Template {' + name + '}', metadata={
        'tags': ['markdown-template:' + name] + (['commentary'] if name in COMMENTARY_TEMPLATES else [])
        + (['optional'] if name in OPTIONAL_TEMPLATES else [])}) for name in TEMPLATES]
    names = set(TEMPLATES) - {'executive-summary'}
    if not commentary:
        names -= COMMENTARY_TEMPLATES
    cells += [nbformat.v4.new_code_cell('render', outputs=[output('markdown', name)])
              for name in sorted(names | {'article-appendix'})]
    cells += [nbformat.v4.new_code_cell('render', outputs=[output('figure', name)]) for name in FIGURE_NAMES]
    cells += [nbformat.v4.new_code_cell('render', outputs=[output('table', name)]) for name in REPORT_TABLES]
    cells += [nbformat.v4.new_code_cell('finalize', metadata={'tags': ['report_internal']}, outputs=[
        nbformat.v4.new_output('display_data', data={DEFERRED_MARKDOWN_MIME: {
            'executive-summary': 'Resolved summary' if commentary else ''
        }})])]
    return nbformat.v4.new_notebook(cells=cells)


@pytest.mark.parametrize('commentary', [True, False])
def test_required_report_outputs_and_internal_precedence(commentary):
    nb = report_notebook(commentary)
    validate_templates(nb)
    validate_report_outputs(nb)
    nb.cells.append(nbformat.v4.new_code_cell('debug', metadata={'tags': ['report_internal']},
                                            outputs=[deepcopy(nb.cells[-2].outputs[0])]))
    validate_report_outputs(nb)
    nb.cells[-1].metadata.tags = []
    with pytest.raises(ValueError, match='duplicate'):
        validate_report_outputs(nb)


def test_an_optional_template_may_be_left_out_of_the_report():
    nb = report_notebook()
    nb.cells = [
        cell for cell in nb.cells
        if not any(output.get('metadata', {}).get(OUTPUT_KEY, {}).get('name') == 'state-summary'
                   for output in cell.get('outputs', []))
    ]
    validate_report_outputs(nb)


@pytest.mark.parametrize('problem', ['duplicate', 'empty', 'alt'])
def test_incomplete_report_outputs_fail(problem):
    nb = report_notebook()
    index = next(i for i, cell in enumerate(nb.cells) if cell.get('outputs')
                 and cell.outputs[0].metadata.get(OUTPUT_KEY, {}).get('kind') == 'figure')
    if problem == 'duplicate':
        nb.cells.append(deepcopy(nb.cells[index]))
    elif problem == 'empty':
        nb.cells[index].outputs[0].data['image/png'] = ''
    else:
        nb.cells[index].outputs[0].metadata[OUTPUT_KEY]['alt'] = ''
    with pytest.raises(ValueError):
        validate_report_outputs(nb)


def test_figures_and_tables_are_not_listed_in_advance_but_texts_are():
    nb = report_notebook()
    nb.cells = [cell for cell in nb.cells if not any(
        o.get('metadata', {}).get(OUTPUT_KEY, {}).get('kind') in ('figure', 'table') for o in cell.get('outputs', []))]
    validate_report_outputs(nb)  # a report without figures or tables is the notebook's choice
    nb.cells.append(nbformat.v4.new_code_cell('x', outputs=[output('figure', 'any_safe_name')]))
    nb.cells.append(nbformat.v4.new_code_cell('x', outputs=[output('table', 'another-safe-name')]))
    validate_report_outputs(nb)
    for kind, name in [('figure', '../escape'), ('table', 'Not Safe')]:
        bad = deepcopy(nb)
        bad.cells.append(nbformat.v4.new_code_cell('x', outputs=[output(kind, name)]))
        with pytest.raises(ValueError, match='Invalid report output name'):
            validate_report_outputs(bad)
    bad = deepcopy(nb)
    bad.cells.append(nbformat.v4.new_code_cell('x', outputs=[output('markdown', 'not-a-report-text')]))
    with pytest.raises(ValueError, match='Unexpected or duplicate'):
        validate_report_outputs(bad)  # a text the report does not declare is refused
    bad = deepcopy(nb)
    bad.cells.append(deepcopy(bad.cells[-1]))
    with pytest.raises(ValueError, match='Unexpected or duplicate'):
        validate_report_outputs(bad)  # and a figure or table is written once


def test_a_missing_report_text_fails():
    nb = report_notebook()
    nb.cells = [cell for cell in nb.cells if not any(
        o.get('metadata', {}).get(OUTPUT_KEY, {}).get('name') == 'article-appendix' for o in cell.get('outputs', []))]
    with pytest.raises(ValueError, match='Missing required report outputs'):
        validate_report_outputs(nb)


def test_a_figures_alt_text_comes_from_its_own_output():
    nb = report_notebook()
    nb.cells[next(i for i, cell in enumerate(nb.cells) if cell.get('outputs')
                  and cell.outputs[0].metadata.get(OUTPUT_KEY, {}).get('kind') == 'figure')] \
        .outputs[0].metadata[OUTPUT_KEY]['alt'] = 'Written beside the plot.'
    validate_report_outputs(nb)  # any non-blank text is accepted; the notebook owns the wording
    assert figure_alt_texts(nb)[FIGURE_NAMES[0]] == 'Written beside the plot.'
    assert set(figure_alt_texts(nb)) == set(FIGURE_NAMES)


def test_template_names_must_be_unique_and_on_markdown_cells():
    nb = report_notebook()
    nb.cells.append(deepcopy(nb.cells[1]))
    with pytest.raises(ValueError, match='unique'):
        validate_templates(nb)
    nb = report_notebook()
    nb.cells.append(nbformat.v4.new_code_cell('x', metadata={'tags': ['markdown-template:on-code']}))
    with pytest.raises(ValueError, match='Markdown cells'):
        validate_templates(nb)


def test_a_template_cell_is_an_output_unless_it_is_optional_commentary_or_internal():
    nb = report_notebook()
    nb.cells = [c for c in nb.cells if not any(
        o.get('metadata', {}).get(OUTPUT_KEY, {}).get('name') == 'intro' for o in c.get('outputs', []))]
    with pytest.raises(ValueError, match="intro"):
        validate_report_outputs(nb)  # the notebook has an `intro` template and never rendered it
    nb.cells = [c for c in nb.cells if 'markdown-template:intro' not in c.metadata.get('tags', [])]
    validate_report_outputs(nb)  # a report without that section is the notebook's choice
    nb.cells.append(nbformat.v4.new_markdown_cell('Blog', metadata={'tags': ['markdown-template:blog', 'report_internal']}))
    validate_report_outputs(nb)  # notebook-only prose is no output


def test_the_declaration_cell_is_read_without_running_it():
    assert read_declaration(report_notebook()) == DECLARATION
    for source, message in [("REPORT_STEM = 'bad name'", 'plain file name'), ("REPORT_STEM = 'A'\nOTHER = 1", 'Unknown'),
                            ("REPORT_STEM = 'A'\nREQUIRED_OUTPUTS = ('Bad Name',)", 'Invalid report output name'),
                            ("REPORT_STEM = open('x')", 'literal')]:
        nb = nbformat.v4.new_notebook(cells=[nbformat.v4.new_code_cell(source, metadata={'tags': ['report-declaration']})])
        with pytest.raises(ValueError, match=message):
            read_declaration(nb)
    with pytest.raises(ValueError, match='exactly one'):
        read_declaration(nbformat.v4.new_notebook())


def test_parameters_must_include_the_names_a_run_supplies_but_may_add_more():
    names = ['INCLUDE_COMMENTARY', 'REPRODUCE_PUBLICATION', 'INPUT_DIR', 'OUTPUT_DIR', 'TEMPLATE_NOTEBOOK_PATH']
    cell = lambda ns: nbformat.v4.new_notebook(cells=[nbformat.v4.new_code_cell(
        '\n'.join(f'{n} = 1' for n in ns), metadata={'tags': ['parameters']})])
    validate_parameters(cell(names + ['LOCALITY_DIR']))
    with pytest.raises(ValueError, match='INPUT_DIR'):
        validate_parameters(cell([n for n in names if n != 'INPUT_DIR']))


def test_only_explicit_report_representations_survive_filtering():
    marked = output('markdown', 'article-appendix')
    marked.data['text/html'] = '<b>UNINTENDED HTML</b>'
    nb = nbformat.v4.new_notebook(cells=[
        nbformat.v4.new_code_cell('debug', outputs=[
            nbformat.v4.new_output('stream', text='PRIVATE LOG'),
            nbformat.v4.new_output('execute_result', data={'text/html': '<table>QA</table>'}, execution_count=1),
            marked,
        ]),
        nbformat.v4.new_code_cell('internal', metadata={'tags': ['report_internal']},
                                 outputs=[output('markdown', 'article-appendix')]),
    ])
    filter_report_outputs(nb)
    assert len(nb.cells[0].outputs) == 1
    assert nb.cells[0].outputs[0].data == {'text/markdown': 'intended'}
    assert nb.cells[1].outputs == []


def test_artifact_inventory_requires_every_file_and_nonempty_bytes(tmp_path):
    with pytest.raises(ValueError, match='Missing or empty'):
        validate_artifacts(tmp_path, DECLARATION)
    for name in REPORT_FILES:
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b'synthetic fixture')
    validate_artifacts(tmp_path, DECLARATION)
    (tmp_path / REPORT_FILES[0]).write_bytes(b'')
    with pytest.raises(ValueError, match='Missing or empty'):
        validate_artifacts(tmp_path, DECLARATION)


def test_the_manifest_is_required_only_of_a_sealed_folder(tmp_path):
    for name in REPORT_FILES:
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b'synthetic fixture')
    validate_artifacts(tmp_path, DECLARATION)  # what the exporter checks at its end: no manifest yet
    with pytest.raises(ValueError, match=r"\['manifest.json'\]"):
        validate_artifacts(tmp_path, DECLARATION, sealed=True)
    (tmp_path / 'manifest.json').write_bytes(b'{}')
    validate_artifacts(tmp_path, DECLARATION, sealed=True)


def test_figure_identity_alt_and_numbering(tmp_path, monkeypatch):
    captured = []
    monkeypatch.setattr('flock.plots.display', lambda fig, **kwargs: captured.append(kwargs))
    manager = FigureManager(tmp_path)
    fig = Figure()
    ax = fig.subplots()
    ax.set_title('Existing title')
    name = FIGURE_NAMES[0]
    manager.render(fig, name, alt_text='A line chart of daily searches.')
    assert ax.get_title() == 'Figure 1. Existing title'
    assert captured[0]['metadata'][OUTPUT_KEY]['alt'] == 'A line chart of daily searches.'
    for blank in ('', '   ', None):
        with pytest.raises(ValueError, match='Missing alt text for figure'):
            manager.render(fig, FIGURE_NAMES[1], alt_text=blank)
    with pytest.raises(TypeError):
        manager.render(fig, FIGURE_NAMES[1])  # alt text is required
    with pytest.raises(ValueError, match='Invalid'):
        manager.render(fig, '../escape', alt_text='x')
    assert manager.number == 1


def test_rerunning_a_figure_cell_replaces_it_and_keeps_its_number(tmp_path, monkeypatch):
    captured = []
    monkeypatch.setattr('flock.plots.display', lambda fig, **kwargs: captured.append(kwargs))
    manager = FigureManager(tmp_path)
    first, second = FIGURE_NAMES[:2]

    def titled(text):
        fig = Figure()
        fig.subplots().set_title(text)
        return fig

    manager.render(titled('One'), first, alt_text='one')
    manager.render(titled('Two'), second, alt_text='two')
    again = titled('One, rerun')
    manager.render(again, first, alt_text='one')  # rerunning the first cell, after the second figure exists
    assert again.axes[0].get_title() == 'Figure 1. One, rerun'
    assert manager.number == 2 and manager.numbers == {first: 1, second: 2}
    manager.render(titled('Three'), next(name for name in FIGURE_NAMES if name not in manager.numbers), alt_text='three')
    assert manager.number == 3  # the next new figure follows the highest number


def test_unnumbered_figure_is_saved_for_reuse_without_report_output(tmp_path):
    manager = FigureManager(tmp_path)
    fig = Figure()
    fig.subplots().set_title('Standalone agency-state chart')

    path = manager.save_unnumbered(fig, 'agency-state-pie')

    assert path == tmp_path / 'figures-unnumbered' / 'agency-state-pie.png'
    assert path.is_file() and path.stat().st_size > 0
    assert manager.number == 0
    assert manager.save_unnumbered(Figure(), 'agency-state-pie') == path  # a rerun replaces it


def test_qa_preview_has_no_report_identity(monkeypatch):
    captured = []
    monkeypatch.setattr('flock.report_display.display', lambda obj, **kwargs: captured.append(kwargs))
    renderer = ReportDisplay()
    frame = pd.DataFrame({'count': [1, 2]})
    renderer.preview_table(frame, 'QA', limit=1)
    assert captured == [{}]
    renderer.display_table(frame, 'Report caption', name='home-county-agencies')
    assert captured[-1]['metadata'][OUTPUT_KEY] == {'kind': 'table', 'name': 'home-county-agencies'}
    assert renderer._table_number == 1


def test_rerunning_a_table_cell_keeps_its_number(monkeypatch):
    shown = []
    monkeypatch.setattr('flock.report_display.display', lambda obj, **kwargs: shown.append(obj.caption))
    renderer = ReportDisplay()
    frame = pd.DataFrame({'count': [1, 2]})
    for caption, name in (('First', 'first'), ('Second', 'second'), ('First, rerun', 'first'), ('Third', 'third')):
        renderer.display_table(frame, caption, name=name)
    assert shown == ['Table 1. First', 'Table 2. Second', 'Table 1. First, rerun', 'Table 3. Third']


def test_an_unnumbered_figure_keeps_its_title_and_can_name_a_row(tmp_path, monkeypatch):
    captured = []
    monkeypatch.setattr('flock.plots.display', lambda fig, **kwargs: captured.append(kwargs))
    manager = FigureManager(tmp_path)
    fig = Figure()
    ax = fig.subplots()
    ax.set_title('60% outside the county')

    manager.render(fig, 'county_pie', alt_text='Searches outside the county', numbered=False, row='geography')

    assert ax.get_title() == '60% outside the county'  # no figure number is added
    assert manager.number == 0 and manager.numbers == {}
    assert captured[0]['metadata'][OUTPUT_KEY] == {
        'kind': 'figure', 'name': 'county_pie', 'alt': 'Searches outside the county', 'row': 'geography'}
    assert (tmp_path / 'figures-unnumbered' / 'county_pie.png').is_file()
    assert not (tmp_path / 'county_pie.png').exists()  # only numbered figures are copied to the export folder
    fig_without_title = Figure()
    fig_without_title.subplots()
    manager.render(fig_without_title, 'plain', alt_text='No title needed', numbered=False)  # and no row is needed
    assert 'row' not in captured[1]['metadata'][OUTPUT_KEY]
    with pytest.raises(ValueError, match='Invalid'):
        manager.render(Figure(), 'bad_row', alt_text='x', numbered=False, row='Not Safe')


def test_figure_rows_come_from_the_figures_own_outputs():
    nb = nbformat.v4.new_notebook()
    out = output('figure', 'one')
    out.metadata[OUTPUT_KEY]['row'] = 'pair'
    nb.cells = [nbformat.v4.new_code_cell('x', outputs=[out, output('figure', 'two')])]
    assert figure_rows(nb) == {'one': 'pair'}


def test_consecutive_figures_of_one_row_become_a_table_row():
    # nbconvert puts each image on its own line, between lines holding only spaces
    markdown = '\n'.join([
        'Text before.', '',
        '    ', '![Alt one](r_files/one.png)', '    ', '', '',
        '    ', '![Alt two](r_files/two.png)', '    ', '',
        'Caption.', '',
        '![Alone](r_files/solo.png)', '',
        '![Other row](r_files/three.png)',
    ])
    result = lay_out_figure_rows(markdown, {'one': 'pair', 'two': 'pair', 'three': 'other'})
    assert result.split('\n') == [
        'Text before.', '',
        '    ',
        '| ![Alt one](r_files/one.png){width=3in} | ![Alt two](r_files/two.png){width=3in} |',
        '|:---:|:---:|',
        '    ', '',
        'Caption.', '',
        '![Alone](r_files/solo.png)', '',
        '![Other row](r_files/three.png)',
    ]


def test_a_figure_row_is_split_where_the_row_name_changes():
    markdown = '![A](f/a.png)\n\n![B](f/b.png)\n\n![C](f/c.png)'
    result = lay_out_figure_rows(markdown, {'a': 'x', 'b': 'x', 'c': 'y'})
    assert result.split('\n') == [
        '| ![A](f/a.png){width=3in} | ![B](f/b.png){width=3in} |', '|:---:|:---:|', '', '![C](f/c.png)']
