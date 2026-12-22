"""Saginaw Township (MI) PD's FOIA response, printed to PDF from spreadsheets.

What is particular to these PDFs:

- Search Time and Search Type overflow into each other on the audit logs, and a long Filters list spills
  across the columns to its right. Text from different cells overlaps, so it cannot be split by position;
  ``AuditTable.repair_first_line`` rebuilds those two cells from their patterns and returns anything left
  over to Filters. If another department's printouts show the same overlap, move this repair to the base.
- The Organization Audit's License Plate column is covered by a black bar and has no text under it.
  Nothing to repair; the plates are not in the PDF.
- Multi-line cells are clipped by the print (Time Frame, Entity Details). That is reported, not repaired.
"""
import re

from .flock import AUDIT_COLUMNS, SEARCH_TIME, SEARCH_TYPE, UUID, FlockPdf
from .tables import PdfTable


class AuditTable(PdfTable):
    columns = AUDIT_COLUMNS
    row_start = UUID

    def repair_first_line(self, words, starts, cells):
        time_i, type_i, filters_i = (self.columns.index(c) for c in ("Search Time", "Search Type", "Filters"))
        if (SEARCH_TIME.fullmatch(" ".join(cells.get(time_i, [])))
                and SEARCH_TYPE.fullmatch(" ".join(cells.get(type_i, [])))):
            return cells                     # a clean row
        if time_i not in starts:
            return cells
        tokens = [w["text"] for w in words if w["x0"] >= starts[time_i] - 3]
        date = next((t for t in tokens if re.fullmatch(r"\d\d/\d\d/\d{4},", t)), None)
        clock = next((t for t in tokens if re.fullmatch(r"\d\d:\d\d:\d\d", t)), None)
        meridiem = next((t for t in tokens if t in ("AM", "PM")), None)
        kind = next((t for t in tokens if t in ("search", "lookup")), None)
        if not (date and clock and meridiem and kind):
            return cells                     # not recognisable: leave it for validate() to report
        rest = list(tokens)
        for token in (date, clock, meridiem, "UTC", kind):
            rest.remove(token)
        for i, token in enumerate(rest):
            if token == "-" and rest[i + 1:i + 2] == ["Mobile"]:
                kind += " - Mobile"
                del rest[i:i + 2]
                break
        for index in range(time_i, len(self.columns)):
            cells.pop(index, None)
        cells[time_i] = [f"{date} {clock} {meridiem} UTC"]
        cells[type_i] = [kind]
        if rest:
            cells[filters_i] = cells.get(filters_i, []) + rest
        return cells


class SaginawTownship(FlockPdf):
    locality = "saginaw-twp"

    def table(self, kind):
        return AuditTable() if kind in ("organization", "network") else super().table(kind)
