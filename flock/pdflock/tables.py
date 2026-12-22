"""Rebuild a table from a PDF that was printed from a spreadsheet or CSV.

This is the generic core: it knows nothing about Flock. Columns come from the x positions of the header
words, rows from y position. It copes with the layouts "print to PDF" produces:

- the header appears only on the first page (rows continue on later pages);
- a wide table split across pages by column (rows are matched across those pages by their y band);
- a cell that wrapped onto further lines, merged into the row above;
- header cells that overlap in the print (``Promp`` / ``tModeration``).

What the print dropped (clipped cells) cannot be recovered; ``Table`` only rebuilds what is in the PDF's
text layer. A scanned PDF has no text layer and needs OCR, which this does not do.

Subclasses of ``PdfTable`` supply the columns and a row-start test, and may override ``repair_first_line``
for artefacts of one print driver.
"""
import re
from collections import defaultdict
from pathlib import Path

import pdfplumber


class PdfTable:
    columns: list[str] = []
    row_start: re.Pattern[str] | None = None  # matched against column 0's text; None: any non-empty cell starts a row
    line_tolerance = 1.5       # points: words this close in y are one line
    cell_gap = 3.0             # points: words closer than this on a continuation line are one cell

    # -- hooks ---------------------------------------------------------------------------------------
    def repair_first_line(self, words, starts, cells):
        """Fix a row's first line when cells overlapped in the print. `cells` is {column index: [tokens]};
        return the (possibly corrected) cells. The default changes nothing."""
        return cells

    # -- layout --------------------------------------------------------------------------------------
    def lines(self, page):
        words = page.extract_words(x_tolerance=1.5, use_text_flow=True)
        words.sort(key=lambda w: w["top"])
        lines: list[list[dict]] = []
        for word in words:
            if lines and abs(word["top"] - lines[-1][0]["top"]) <= self.line_tolerance:
                lines[-1].append(word)
            else:
                lines.append([word])
        return [sorted(line, key=lambda w: w["x0"]) for line in lines]

    def header_starts(self, header_lines):
        """{column index: x0}. Pass 1 finds each whole header phrase on one line. Pass 2 handles overlapped
        header cells: first token or suffix, over the words pass 1 did not use."""
        found: dict[int, float] = {}
        used: set[int] = set()
        for line in header_lines:
            for index, column in enumerate(self.columns):
                tokens = column.split()
                for j in range(len(line) - len(tokens) + 1):
                    span = line[j:j + len(tokens)]
                    if [w["text"] for w in span] == tokens and not any(id(w) in used for w in span):
                        found[index] = span[0]["x0"]
                        used.update(id(w) for w in span)
                        break
        words = [w for line in header_lines for w in line if id(w) not in used]
        for index, column in enumerate(self.columns):
            if index in found:
                continue
            first = column.split()[0]
            candidates = [w["x0"] for w in words if w["text"] == first]
            candidates += [w["x0"] + (w["x1"] - w["x0"]) * (len(w["text"]) - len(first)) / len(w["text"])
                           for w in words if len(w["text"]) > len(first) and w["text"].endswith(first)]
            if candidates:
                found[index] = min(candidates)
        return found

    def is_header_line(self, line):
        vocabulary = {token for column in self.columns for token in column.split()}
        blob = "".join(self.columns).replace(" ", "")
        return all(w["text"] in vocabulary or w["text"] in blob for w in line)

    @staticmethod
    def segments(line, gap):
        parts = [[line[0]]]
        for word in line[1:]:
            if word["x0"] - parts[-1][-1]["x1"] <= gap:
                parts[-1].append(word)
            else:
                parts.append([word])
        return parts

    # -- extraction ----------------------------------------------------------------------------------
    def extract(self, path):
        """The table's rows, one list of cell text per row (wrapped lines joined with a newline)."""
        rows: list[list[str]] = []
        starts: dict[int, float] | None = None
        bands: list[float] = []
        objects: list[list[str]] = []
        current: list[str] = []
        with pdfplumber.open(Path(path)) as pdf:
            for page in pdf.pages:
                lines = self.lines(page)
                count = 0
                while count < len(lines) and self.is_header_line(lines[count]):
                    count += 1
                if count:
                    starts = self.header_starts(lines[:count])
                if not starts:
                    raise ValueError(f"{path}: no header found before the data")
                order = sorted(starts)
                xs = [starts[i] for i in order]

                def column_of(x, order=order, xs=xs):
                    return order[max([j for j, s in enumerate(xs) if x >= s - 3], default=0)]

                if 0 in starts:   # this page holds the first column, so it holds the rows' starts
                    bands, objects = [], []
                    for line in lines[count:]:
                        cells = defaultdict(list)
                        for word in line:
                            cells[column_of(word["x0"])].append(word["text"])
                        key = " ".join(cells.get(0, []))
                        starts_row = bool(key) if self.row_start is None else bool(self.row_start.match(key))
                        if starts_row:
                            current = [""] * len(self.columns)
                            bands.append(line[0]["top"])
                            objects.append(current)
                            rows.append(current)
                            cells = self.repair_first_line(line, starts, cells)
                        elif not bands:
                            raise ValueError(f"{path}: data before the first row: {line[0]['text']}")
                        else:   # a continuation line: touching words are one cell, even past their column
                            cells = defaultdict(list)
                            for part in self.segments(line, self.cell_gap):
                                cells[column_of(part[0]["x0"])].extend(w["text"] for w in part)
                        for index, tokens in cells.items():
                            text = " ".join(tokens)
                            current[index] = current[index] + "\n" + text if current[index] else text
                else:             # more columns of the rows on the previous page
                    for line in lines[count:]:
                        band = max([j for j, top in enumerate(bands) if top <= line[0]["top"] + 1.5], default=0)
                        cells = defaultdict(list)
                        for word in line:
                            cells[column_of(word["x0"])].append(word["text"])
                        row = objects[band]
                        for index, tokens in cells.items():
                            text = " ".join(tokens)
                            row[index] = row[index] + "\n" + text if row[index] else text
        return rows
