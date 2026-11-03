"""Notebook-local rendering helpers for report tables."""

from IPython.display import Markdown, display


class ReportDisplay:
    """Render numbered tables while keeping the counter with one report run."""

    def __init__(self):
        self._table_number = 0

    def display_table(self, frame, caption):
        """Display a complete DataFrame with the next sequential table caption."""
        self._table_number += 1
        numbered_caption = f"Table {self._table_number}. {caption}"
        display(frame.style.set_caption(numbered_caption).hide(axis="index"))

    def preview_table(self, frame, caption, *, columns=None, limit=20,
                      rename=None, export_name=None):
        """Display a selected, limited table preview with a numbered caption."""
        selected = frame.loc[:, columns] if columns is not None else frame
        if rename:
            selected = selected.rename(columns=rename)
        self.display_table(selected.head(limit), caption)
        if len(frame) > limit:
            if export_name:
                note = (f"Showing {limit:,} of {len(frame):,} rows; the complete table "
                        f"is exported as `{export_name}`.")
            else:
                note = f"Showing {limit:,} of {len(frame):,} rows."
            display(Markdown(note))
