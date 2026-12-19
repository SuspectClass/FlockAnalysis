"""Notebook-local rendering helpers for report tables."""

from IPython.display import Markdown, display
from .report_contract import OUTPUT_KEY, safe_name


def report_markdown(text: str, name: str) -> None:
    """Identify intended narrative in saved outputs; ordinary display stays local."""
    display(Markdown(text), metadata={OUTPUT_KEY: {'kind': 'markdown', 'name': safe_name(name)}})


class ReportDisplay:
    """Render numbered tables while keeping the counter with one report run."""

    def __init__(self):
        self._table_number = 0
        self._table_numbers: dict[str, int] = {}  # a table keeps its number when its cell is rerun

    def display_table(self, frame, caption, *, name):
        """Display a complete DataFrame with the next sequential table caption."""
        safe_name(name)
        if name not in self._table_numbers:
            self._table_number += 1
            self._table_numbers[name] = self._table_number
        numbered_caption = f"Table {self._table_numbers[name]}. {caption}"
        display(frame.style.set_caption(numbered_caption).hide(axis="index"),
                metadata={OUTPUT_KEY: {"kind": "table", "name": name}})

    def preview_table(self, frame, caption, *, columns=None, limit=20,
                      rename=None, export_name=None, name=None):
        """Display a selected, limited table preview with a numbered caption."""
        selected = frame.loc[:, columns] if columns is not None else frame
        if rename:
            selected = selected.rename(columns=rename)
        if name is None:
            display(selected.head(limit))
            return
        self.display_table(selected.head(limit), caption, name=name)
        if len(frame) > limit:
            if export_name:
                note = (f"Showing {limit:,} of {len(frame):,} rows; the complete table "
                        f"is exported as `{export_name}`.")
            else:
                note = f"Showing {limit:,} of {len(frame):,} rows."
            report_markdown(note, name + "-note")
