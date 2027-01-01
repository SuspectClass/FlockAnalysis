"""Export the rendered story notebook to Markdown and Word."""
import re
import shutil
import subprocess
from html.parser import HTMLParser
from pathlib import Path

from .report_contract import (
    OUTPUT_KEY, read_declaration, required_markdown,
    safe_name, validate_templates, validate_artifacts, validate_parameters,
)

from civic_notebook_tools.provenance.run_manifest import mark_mixed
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
        """Write the report's files into `output_dir`, from what this run's cells displayed.

        A run by `poe execute` calls this in the notebook itself; the runner then seals the folder. A folder
        that already holds a complete run's manifest is marked mixed, since its files are no longer that run's.
        """
        if self.failed_cells:
            raise ValueError(
                "Interactive run contains cell errors; rerun the failed cells before exporting"
            )
        for cell in self.notebook.cells:
            if cell.cell_type == "code":
                cell.outputs = self.outputs.get(cell.source.strip(), [])
        written = _write_report(self.notebook, output_dir)
        mark_mixed(Path(output_dir), 'the report was rewritten by InteractiveReport.write')
        return written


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
    """Require each declared report text once, with commentary-mode awareness.

    Figures and tables are not declared in advance: each is written where the notebook renders it, once, under a
    safe name, and a figure needs alt text.
    """
    values = [output.get('data', {}).get(DEFERRED_MARKDOWN_MIME, {})['executive-summary']
              for cell in notebook.cells for output in cell.get('outputs', [])
              if 'executive-summary' in output.get('data', {}).get(DEFERRED_MARKDOWN_MIME, {})]
    if len(values) != 1 or not isinstance(values[0], str):
        raise ValueError('Require exactly one final executive-summary value')
    required_markdown_names, allowed_markdown = required_markdown(
        notebook, read_declaration(notebook), with_commentary=bool(values[0]))
    required = {('markdown', name) for name in required_markdown_names}
    allowed = {('markdown', name) for name in allowed_markdown}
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
            if kind in ('figure', 'table'):
                safe_name(name)
            elif key not in allowed:
                raise ValueError(f'Unexpected or duplicate report output: {key}')
            if key in seen:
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


def figure_rows(notebook):
    """The row each figure belongs to, for the figures that sit side by side with others."""
    found = {}
    for cell in notebook.cells:
        for output in cell.get('outputs', []):
            payload = output.get('metadata', {}).get(OUTPUT_KEY)
            if isinstance(payload, dict) and payload.get('kind') == 'figure' and payload.get('row'):
                found[payload['name']] = payload['row']
    return found


PAGE_WIDTH_INCHES = 6


def lay_out_figure_rows(markdown, rows):
    """Turn each run of consecutive figures that share a row into one table row, side by side.

    `markdown` holds each figure as an image on a line of its own; `rows` maps a figure's name to its row. Only blank
    lines may separate the figures of a row.
    """
    lines = markdown.split('\n')
    result: list[str] = []
    index = 0

    def figure(line):
        image = re.fullmatch(r'\s*(!\[[^\]]*\]\(([^)]+)\))\s*', line)
        return (image.group(1), rows.get(Path(image.group(2)).stem)) if image else (None, None)

    while index < len(lines):
        image, row = figure(lines[index])
        if row is None:
            result.append(lines[index])
            index += 1
            continue
        images, end = [image], index
        for position in range(index + 1, len(lines)):
            if not lines[position].strip():
                continue
            next_image, next_row = figure(lines[position])
            if next_row != row:
                break
            images.append(next_image)
            end = position
        if len(images) == 1:
            result.append(lines[index])
        else:
            width = PAGE_WIDTH_INCHES / len(images)
            cells = [f'{image}{{width={width:g}in}}' for image in images]
            result += ['| ' + ' | '.join(cells) + ' |', '|' + ':---:|' * len(images)]
        index = end + 1
    return '\n'.join(result)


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
    if markdown.startswith('% {'):
        saved = [
            output.get('data', {}).get(DEFERRED_MARKDOWN_MIME, {})['data-methods-guide']
            for cell in notebook.cells
            for output in cell.get('outputs', [])
            if 'data-methods-guide' in output.get('data', {}).get(DEFERRED_MARKDOWN_MIME, {})
        ]
        if len(saved) != 1 or not isinstance(saved[0], str) or not saved[0].startswith('% '):
            raise ValueError('Missing or duplicate rendered Data and Methods Guide; run notebook finalization')
        markdown = saved[0]
    output_dir = Path(output_dir)
    stem = re.sub(r'[^\w-]+', '_', markdown.splitlines()[0].removeprefix('% ')).strip('_')
    return write_markdown_docx(
        markdown,
        output_dir / f'{stem}.md',
        output_dir / f'{stem}.docx',
        resource_path=output_dir,
    )


def _write_report(notebook, output_dir, *, deferred_markdown=None):
    output_dir = Path(output_dir)
    if shutil.which('pandoc') is None:
        raise RuntimeError('Pandoc is required to create the report .docx.')
    declaration = read_declaration(notebook)
    stem = declaration.stem
    validate_templates(notebook)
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

    media_dir_name = f"{stem}_files"
    media_dir = output_dir / media_dir_name
    media_dir.mkdir(parents=True, exist_ok=True)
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
    markdown = lay_out_figure_rows(markdown, figure_rows(notebook))
    # HTML table styling is notebook-specific and otherwise bloats the Markdown.
    markdown = re.sub(r"(?is)<style\b[^>]*>.*?</style\s*>", "", markdown)
    # Convert rendered Styler tables to pipe tables so Markdown readers show
    # them natively and Pandoc creates real, captioned Word tables.
    markdown = re.sub(
        r"(?is)<table\b[^>]*>.*?</table\s*>",
        lambda match: _html_table_to_markdown(match.group(0)),
        markdown,
    )

    markdown_path = output_dir / f"{stem}.md"
    docx_path = output_dir / f"{stem}.docx"
    write_markdown_docx(
        markdown,
        markdown_path,
        docx_path,
        resource_path=output_dir,
        markdown_format="markdown+raw_html+pipe_tables+table_captions-implicit_figures",
    )
    validate_artifacts(output_dir, declaration)
    return markdown_path, docx_path
