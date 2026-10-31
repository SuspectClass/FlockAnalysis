"""Export the rendered story notebook to Markdown and Word."""
import re
import shutil
import subprocess
from html.parser import HTMLParser
from pathlib import Path

from nbconvert import MarkdownExporter
from nbconvert.preprocessors import Preprocessor, TagRemovePreprocessor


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


def write_report(notebook_path, output_dir):
    """Write a portable Markdown report and make the DOCX from that Markdown."""
    notebook_path = Path(notebook_path)
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    exporter = MarkdownExporter()
    exporter.exclude_input = True
    remove_internal_cells = TagRemovePreprocessor()
    remove_internal_cells.remove_cell_tags = {"report_internal"}
    exporter.register_preprocessor(remove_internal_cells, enabled=True)
    exporter.register_preprocessor(_RemoveMarkdownTemplatePreprocessor(), enabled=True)
    markdown, resources = exporter.from_filename(str(notebook_path))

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
    pandoc = shutil.which("pandoc")
    if pandoc is None:
        raise RuntimeError("Pandoc is required to create Novi_Flock_Analysis.docx.")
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
