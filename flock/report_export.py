"""Export the rendered story notebook to Markdown and Word."""
import re
import shutil
import subprocess
from html.parser import HTMLParser
from pathlib import Path

from .report_contract import (
    OUTPUT_KEY, REPORT_STEM, FIGURE_NAMES, TEMPLATES, COMMENTARY_TEMPLATES,
    REPORT_TABLES, validate_templates, validate_artifacts, validate_parameters,
)

from .run_manifest import mark_mixed
import nbformat
from nbconvert import MarkdownExporter
from nbconvert.preprocessors import Preprocessor, TagRemovePreprocessor

DEFERRED_MARKDOWN_MIME = "application/vnd.flock.deferred-markdown+json"


class InteractiveReport:
    """Collect current-run displays against source cells, independent of autosave."""

    def __init__(self, notebook_path):
        from IPython import get_ipython
        from copy import deepcopy

        self.shell = get_ipython()
        if self.shell is None:
            raise RuntimeError("Interactive report capture requires an IPython kernel")
        previous = getattr(self.shell, "_flock_report_capture", None)
        if previous is not None:
            previous.close()
        self.notebook = nbformat.read(notebook_path, as_version=4)
        self.notebook.metadata.pop("papermill", None)
        for cell in self.notebook.cells:
            if cell.cell_type == "code":
                cell.outputs = []
        self.outputs: dict[str, list[nbformat.NotebookNode]] = {}
        self.failed_cells: set[str] = set()
        self.active_cell_source: str | None = None
        self.original_publish = self.shell.display_pub.publish

        def publish(data, metadata=None, **kwargs):
            source = self.shell.history_manager.input_hist_raw[-1].strip()
            self.outputs.setdefault(source, []).append(nbformat.v4.new_output(
                "display_data", data=deepcopy(data), metadata=deepcopy(metadata or {})))
            return self.original_publish(data, metadata=metadata, **kwargs)

        self.shell.display_pub.publish = publish
        self.shell.events.register("pre_run_cell", self._before_cell)
        self.shell.events.register("post_run_cell", self._after_cell)
        self.shell._flock_report_capture = self

    def _before_cell(self, info):
        self.active_cell_source = info.raw_cell.strip()
        self.outputs[self.active_cell_source] = []

    def _after_cell(self, result):
        source = (self.active_cell_source or "").strip()
        if result.error_before_exec or result.error_in_exec:
            self.failed_cells.add(source)
        else:
            self.failed_cells.discard(source)
        self.active_cell_source = None

    def close(self):
        self.shell.display_pub.publish = self.original_publish
        self.shell.events.unregister("pre_run_cell", self._before_cell)
        self.shell.events.unregister("post_run_cell", self._after_cell)
        self.shell._flock_report_capture = None

    def write(self, output_dir):
        if self.failed_cells:
            raise ValueError(
                "Interactive run contains cell errors; rerun the failed cells before exporting"
            )
        for cell in self.notebook.cells:
            if cell.cell_type == "code":
                cell.outputs = self.outputs.get(cell.source.strip(), [])
        return _write_report(self.notebook, output_dir)


def preview_deferred_markdown(key, text):
    """Display a final preview and persist its text for saved-notebook export."""
    from IPython.display import display

    data = {DEFERRED_MARKDOWN_MIME: {key: text}, "text/plain": ""}
    if text:
        data["text/markdown"] = text
    display(data, raw=True)


def resolve_deferred_markdown(notebook, values=None):
    """Resolve the executive-summary template in its original Markdown cell.

    Final previews persist only the resolved text, so CLI export does not need
    analytical globals. Interactive export can supply the current text directly.
    An empty string deliberately omits a block (for example, commentary off).
    Missing or duplicate slots/values fail rather than using an old preview.
    """
    resolved = {}
    if values is None:
        for cell in notebook.cells:
            for output in cell.get("outputs", []):
                for key, text in output.get("data", {}).get(DEFERRED_MARKDOWN_MIME, {}).items():
                    if key in resolved:
                        raise ValueError(f"Duplicate deferred Markdown value: {key}")
                    resolved[key] = text
    else:
        resolved.update(values)
    resolved.pop('data-methods-guide', None)
    seen = set()
    excluded = set()
    for cell in notebook.cells:
        tags = cell.metadata.get("tags", [])
        keys = [tag.split(":", 1)[1] for tag in tags
                if tag == "markdown-template:executive-summary"]
        if "report_internal" in tags:
            excluded.update(keys)
            continue
        if not keys:
            continue
        if cell.cell_type != "markdown" or len(keys) != 1 or keys[0] in seen:
            raise ValueError("The executive-summary template must be a unique Markdown cell")
        key = keys[0]
        seen.add(key)
        if key not in resolved or not isinstance(resolved[key], str):
            raise ValueError(f"Missing final Markdown for {key}; run notebook finalization first")
        cell.source = resolved[key]
        cell.metadata["tags"] = [tag for tag in tags if tag != f"markdown-template:{key}"]
    if set(resolved) - seen - excluded:
        raise ValueError(f"Deferred Markdown has no source slot: {sorted(set(resolved) - seen - excluded)}")
    return notebook


class _RemoveMarkdownTemplatePreprocessor(Preprocessor):
    """Keep editable Markdown templates in the notebook, not the report."""

    def preprocess(self, nb, resources):
        nb.cells = [
            cell for cell in nb.cells
            if not any(
                tag.startswith("markdown-template:")
                for tag in cell.get("metadata", {}).get("tags", [])
            )
        ]
        return nb, resources


class _TableParser(HTMLParser):
    """Read the simple row, cell, and caption structure emitted by Styler."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.rows = []
        self.caption = ""
        self._row = None
        self._cell = None
        self._in_caption = False

    def handle_starttag(self, tag, attrs):
        tag = tag.lower()
        if tag == "tr":
            self._row = []
        elif tag in {"th", "td"} and self._row is not None:
            self._cell = []
        elif tag == "caption":
            self._in_caption = True
        elif tag == "br" and self._cell is not None:
            self._cell.append(" ")

    def handle_endtag(self, tag):
        tag = tag.lower()
        if tag in {"th", "td"} and self._cell is not None and self._row is not None:
            self._row.append("".join(self._cell))
            self._cell = None
        elif tag == "tr" and self._row is not None:
            if self._row:
                self.rows.append(self._row)
            self._row = None
        elif tag == "caption":
            self._in_caption = False

    def handle_data(self, data):
        if self._cell is not None:
            self._cell.append(data)
        elif self._in_caption:
            self.caption += data


def _html_table_to_markdown(table_html):
    parser = _TableParser()
    parser.feed(table_html)
    if not parser.rows:
        return table_html
    width = max(map(len, parser.rows))
    rows = [row + [""] * (width - len(row)) for row in parser.rows]

    def cell(value):
        return re.sub(r"\s+", " ", value).strip().replace("|", r"\|")

    header, *body = rows
    lines = [
        "| " + " | ".join(cell(value) for value in header) + " |",
        "| " + " | ".join("---" for _ in header) + " |",
    ]
    lines.extend("| " + " | ".join(cell(value) for value in row) + " |" for row in body)
    if parser.caption.strip():
        lines.append(": " + re.sub(r"\s+", " ", parser.caption).strip())
    return "\n".join(lines)


def validate_saved_execution(notebook):
    """Reject failed, unexecuted, or interrupted saved notebooks before export."""
    cells = [cell for cell in notebook.cells if cell.cell_type == "code" and cell.source.strip()]
    if not cells or any(cell.get("execution_count") is None for cell in cells):
        raise ValueError("Notebook execution is incomplete; execute every code cell and save first")
    if any(output.get("output_type") == "error" for cell in cells for output in cell.get("outputs", [])):
        raise ValueError("Notebook contains execution errors; export refused")
    papermill = notebook.metadata.get("papermill", {})
    if (papermill.get("exception") or ("end_time" in papermill and not papermill["end_time"])
            or (papermill.get("start_time") and not papermill.get("end_time"))):
        raise ValueError("Papermill execution did not complete successfully")


def filter_report_outputs(notebook):
    """Keep only explicitly identified report representations, in notebook order."""
    for cell in notebook.cells:
        if cell.cell_type != 'code':
            continue
        outputs = []
        if 'report_internal' not in cell.metadata.get('tags', []):
            for output in cell.get('outputs', []):
                payload = output.get('metadata', {}).get(OUTPUT_KEY)
                if not isinstance(payload, dict):
                    continue
                kind = payload.get('kind')
                if not isinstance(kind, str):
                    raise ValueError('Report output has no supported kind')
                mime = {'markdown': 'text/markdown', 'table': 'text/html', 'figure': 'image/png'}.get(kind)
                if mime is None or mime not in output.get('data', {}):
                    raise ValueError('Report output has no supported representation')
                output['data'] = {mime: output['data'][mime]}
                outputs.append(output)
        cell['outputs'] = outputs
    return notebook


def validate_report_outputs(notebook):
    """Require each declared report output once, with commentary-mode awareness."""
    values = [output.get('data', {}).get(DEFERRED_MARKDOWN_MIME, {})['executive-summary']
              for cell in notebook.cells for output in cell.get('outputs', [])
              if 'executive-summary' in output.get('data', {}).get(DEFERRED_MARKDOWN_MIME, {})]
    if len(values) != 1 or not isinstance(values[0], str):
        raise ValueError('Require exactly one final executive-summary value')
    optional_markdown = {'agency-state-summary'}
    required_markdown = set(TEMPLATES) - {'executive-summary'} - optional_markdown
    if not values[0]:
        required_markdown -= COMMENTARY_TEMPLATES
    required_markdown.add('article-appendix')
    required = ({('markdown', name) for name in required_markdown}
                | {('table', name) for name in REPORT_TABLES}
                | {('figure', name) for name in FIGURE_NAMES})
    allowed = required | {('markdown', name) for name in optional_markdown} | {('markdown', 'immigration-agencies-note')}
    seen = set()
    for cell in notebook.cells:
        if 'report_internal' in cell.metadata.get('tags', []):
            continue
        for output in cell.get('outputs', []):
            payload = output.get('metadata', {}).get(OUTPUT_KEY)
            if payload is None:
                continue
            if not isinstance(payload, dict):
                raise ValueError('Invalid report output identity')
            kind, name = payload.get('kind'), payload.get('name')
            if not isinstance(kind, str) or not isinstance(name, str):
                raise ValueError('Report output kind and name must be strings')
            key = (kind, name)
            if key not in allowed or key in seen:
                raise ValueError(f'Unexpected or duplicate report output: {key}')
            seen.add(key)
            mime = {'markdown': 'text/markdown', 'table': 'text/html', 'figure': 'image/png'}[key[0]]
            if not output.get('data', {}).get(mime):
                raise ValueError(f'Empty required report output: {key}')
            if key[0] == 'figure' and not (isinstance(payload.get('alt'), str) and payload['alt'].strip()):
                raise ValueError(f'Missing figure alt text: {key[1]}')
    if required - seen:
        raise ValueError(f'Missing required report outputs: {sorted(required-seen)}')


def figure_alt_texts(notebook):
    """Each figure's name and the alt text its own output carries (validated by `validate_report_outputs`)."""
    found = {}
    for cell in notebook.cells:
        for output in cell.get('outputs', []):
            payload = output.get('metadata', {}).get(OUTPUT_KEY)
            if isinstance(payload, dict) and payload.get('kind') == 'figure':
                found[payload['name']] = payload['alt']
    return found


def write_report(notebook_path, output_dir, *, deferred_markdown=None):
    """Write a portable Markdown report and make the DOCX from that Markdown."""
    notebook_path = Path(notebook_path)
    output_dir = Path(output_dir)
    notebook = nbformat.read(notebook_path, as_version=4)
    validate_saved_execution(notebook)
    written = _write_report(notebook, output_dir, deferred_markdown=deferred_markdown)
    mark_mixed(output_dir, 'report exported again after the run')  # a run seals the folder afterwards
    return written


def write_markdown_docx(markdown_text, markdown_path, docx_path, *, resource_path,
                        margin=None, font_size=None,
                        markdown_format='markdown+pipe_tables-implicit_figures'):
    """Write a standalone Markdown file and its Word copy with Pandoc."""
    pandoc = shutil.which('pandoc')
    if pandoc is None:
        raise RuntimeError(f'Pandoc is required to create {Path(docx_path).name}.')
    markdown_path = Path(markdown_path)
    docx_path = Path(docx_path)
    resource_path = Path(resource_path)
    markdown_path.parent.mkdir(parents=True, exist_ok=True)
    docx_path.parent.mkdir(parents=True, exist_ok=True)
    markdown_path.write_text(markdown_text, encoding='utf-8')
    style_options = []
    if margin is not None:
        style_options.extend(['-V', f'geometry:margin={margin}'])
    if font_size is not None:
        style_options.extend(['-V', f'fontsize={font_size}'])
    subprocess.run(
        [
            pandoc,
            str(markdown_path),
            f'--from={markdown_format}',
            '--to=docx',
            '--resource-path', str(resource_path),
            *style_options,
            '--output', str(docx_path),
        ],
        check=True,
        capture_output=True,
        text=True,
    )
    return markdown_path, docx_path


def data_methods_markdown(notebook):
    """Assemble the companion methods template in reading order."""
    guide_cells = [
        cell
        for cell in notebook.cells
        if cell.cell_type == 'markdown'
        and 'data-methods-guide' in cell.metadata.get('tags', [])
        and cell.source.strip()
    ]
    if not guide_cells:
        raise ValueError('No Data and Methods Guide cells found in the notebook')
    title, *body = guide_cells
    sources = [cell for cell in body if 'data-methods-source' in cell.metadata.get('tags', [])]
    methods = [cell for cell in body if 'data-methods-source' not in cell.metadata.get('tags', [])]
    return '\n\n'.join(cell.source.strip() for cell in [title, *sources, *methods]) + '\n'


def write_data_methods_guide(notebook, output_dir):
    """Export the rendered guide saved during notebook finalization."""
    markdown = data_methods_markdown(notebook)
    if markdown.startswith('# {'):
        saved = [
            output.get('data', {}).get(DEFERRED_MARKDOWN_MIME, {})['data-methods-guide']
            for cell in notebook.cells
            for output in cell.get('outputs', [])
            if 'data-methods-guide' in output.get('data', {}).get(DEFERRED_MARKDOWN_MIME, {})
        ]
        if len(saved) != 1 or not isinstance(saved[0], str) or not saved[0].startswith('# '):
            raise ValueError('Missing or duplicate rendered Data and Methods Guide; run notebook finalization')
        markdown = saved[0]
    output_dir = Path(output_dir)
    stem = re.sub(r'[^\w-]+', '_', markdown.splitlines()[0].removeprefix('# ')).strip('_')
    return write_markdown_docx(
        markdown,
        output_dir / f'{stem}.md',
        output_dir / f'{stem}.docx',
        resource_path=output_dir,
    )


def _write_report(notebook, output_dir, *, deferred_markdown=None):
    output_dir = Path(output_dir)
    if shutil.which('pandoc') is None:
        raise RuntimeError(f'Pandoc is required to create {REPORT_STEM}.docx.')
    validate_templates(notebook, include_blog=True)
    validate_parameters(notebook)
    validate_report_outputs(notebook)

    # Archived runs created before the guide was added remain re-exportable.
    if any('data-methods-guide' in cell.metadata.get('tags', []) for cell in notebook.cells):
        write_data_methods_guide(notebook, output_dir)

    exporter = MarkdownExporter()
    exporter.exclude_input = True
    remove_internal_cells = TagRemovePreprocessor()
    remove_internal_cells.remove_cell_tags = {"report_internal"}
    exporter.register_preprocessor(remove_internal_cells, enabled=True)
    exporter.register_preprocessor(_RemoveMarkdownTemplatePreprocessor(), enabled=True)
    resolve_deferred_markdown(notebook, deferred_markdown)
    filter_report_outputs(notebook)
    alt_texts = figure_alt_texts(notebook)
    markdown, resources = exporter.from_notebook_node(notebook)
    output_dir.mkdir(parents=True, exist_ok=True)

    media_dir_name = f"{REPORT_STEM}_files"
    media_dir = output_dir / media_dir_name
    media_dir.mkdir(parents=True, exist_ok=True)
    geography_images = {
        'agency_searches_outside_oakland_county_print': 'outside-oakland-county.png',
        'agency_searches_outside_michigan_print': 'outside-michigan.png',
    }
    for source_name, image_name in geography_images.items():
        source_path = output_dir / 'figures-unnumbered' / f'{source_name}.png'
        if not source_path.is_file():
            raise FileNotFoundError(f'Missing report chart asset: {source_path}')
        shutil.copyfile(source_path, media_dir / image_name)
    for name, data in resources.get("outputs", {}).items():
        (media_dir / Path(name).name).write_bytes(data)

    # Preserve semantic filenames; Pandoc's implicit captions are disabled below
    # so descriptive alt text does not add visible Word captions.
    def image_link(match):
        name = Path(match.group(1)).stem
        if name not in alt_texts:
            raise ValueError(f'Undeclared report image: {name}')
        return f'![{alt_texts[name]}]({media_dir_name}/{name}.png)'

    markdown = re.sub(r"!\[png\]\(([^)]+)\)", image_link, markdown)
    geography_pair_marker = '<!-- FLOCK_GEOGRAPHY_PIE_PAIR -->'
    if markdown.count(geography_pair_marker) != 1:
        raise ValueError('Require exactly one agency geography chart-pair marker')
    geography_pair = (
        '| ![Searches outside Oakland County](Novi_Flock_Analysis_files/'
        'outside-oakland-county.png){width=3in} | '
        '![Searches outside Michigan](Novi_Flock_Analysis_files/'
        'outside-michigan.png){width=3in} |\n'
        '|:---:|:---:|\n\n'
        'Agency home location'
    )
    markdown = markdown.replace(geography_pair_marker, geography_pair)
    # HTML table styling is notebook-specific and otherwise bloats the Markdown.
    markdown = re.sub(r"(?is)<style\b[^>]*>.*?</style\s*>", "", markdown)
    # Convert rendered Styler tables to pipe tables so Markdown readers show
    # them natively and Pandoc creates real, captioned Word tables.
    markdown = re.sub(
        r"(?is)<table\b[^>]*>.*?</table\s*>",
        lambda match: _html_table_to_markdown(match.group(0)),
        markdown,
    )

    markdown_path = output_dir / f"{REPORT_STEM}.md"
    docx_path = output_dir / f"{REPORT_STEM}.docx"
    write_markdown_docx(
        markdown,
        markdown_path,
        docx_path,
        resource_path=output_dir,
        markdown_format="markdown+raw_html+pipe_tables+table_captions-implicit_figures",
    )
    validate_artifacts(output_dir)
    return markdown_path, docx_path
