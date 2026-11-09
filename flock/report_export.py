"""Export the rendered story notebook to Markdown and Word."""
import re
import shutil
import subprocess
from html.parser import HTMLParser
from pathlib import Path

import nbformat
from nbconvert import MarkdownExporter
from nbconvert.preprocessors import Preprocessor, TagRemovePreprocessor

DEFERRED_MARKDOWN_MIME = "application/vnd.flock.deferred-markdown+json"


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
    if papermill and (papermill.get("exception") or not papermill.get("end_time")):
        raise ValueError("Papermill execution did not complete successfully")


def write_report(notebook_path, output_dir, *, deferred_markdown=None):
    """Write a portable Markdown report and make the DOCX from that Markdown."""
    notebook_path = Path(notebook_path)
    output_dir = Path(output_dir)
    notebook = nbformat.read(notebook_path, as_version=4)
    validate_saved_execution(notebook)
    pandoc = shutil.which("pandoc")
    if pandoc is None:
        raise RuntimeError("Pandoc is required to create Novi_Flock_Analysis.docx.")
    output_dir.mkdir(parents=True, exist_ok=True)

    exporter = MarkdownExporter()
    exporter.exclude_input = True
    remove_internal_cells = TagRemovePreprocessor()
    remove_internal_cells.remove_cell_tags = {"report_internal"}
    exporter.register_preprocessor(remove_internal_cells, enabled=True)
    exporter.register_preprocessor(_RemoveMarkdownTemplatePreprocessor(), enabled=True)
    resolve_deferred_markdown(notebook, deferred_markdown)
    markdown, resources = exporter.from_notebook_node(notebook)

    media_dir_name = "Novi_Flock_Analysis_files"
    media_dir = output_dir / media_dir_name
    media_dir.mkdir(parents=True, exist_ok=True)
    for name, data in resources.get("outputs", {}).items():
        (media_dir / Path(name).name).write_bytes(data)

    # Notebook plot outputs use the generic alt text "png". Since each chart
    # already carries its own figure title, make the image decorative here so
    # Pandoc does not turn "png" into a visible figure caption in Word.
    markdown = re.sub(
        r"!\[png\]\(([^)]+)\)",
        lambda match: f"![]({media_dir_name}/{Path(match.group(1)).name})",
        markdown,
    )
    # HTML table styling is notebook-specific and otherwise bloats the Markdown.
    markdown = re.sub(r"(?is)<style\b[^>]*>.*?</style\s*>", "", markdown)
    # Convert rendered Styler tables to pipe tables so Markdown readers show
    # them natively and Pandoc creates real, captioned Word tables.
    markdown = re.sub(
        r"(?is)<table\b[^>]*>.*?</table\s*>",
        lambda match: _html_table_to_markdown(match.group(0)),
        markdown,
    )

    markdown_path = output_dir / "Novi_Flock_Analysis.md"
    markdown_path.write_text(markdown, encoding="utf-8")
    docx_path = output_dir / "Novi_Flock_Analysis.docx"
    subprocess.run(
        [
            pandoc,
            str(markdown_path),
            "--from=markdown+raw_html+pipe_tables+table_captions",
            "--to=docx",
            "--resource-path",
            str(output_dir),
            "--output",
            str(docx_path),
        ],
        check=True,
        capture_output=True,
        text=True,
    )
    return markdown_path, docx_path
