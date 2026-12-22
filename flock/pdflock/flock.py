"""pdflock: Flock exports that a police department returned as PDFs.

``FlockPdf`` is the base for every locality. It knows Flock's four export kinds, tells them apart by
the PDF's Title (Print to PDF stores the original CSV's file name there), checks the result, and
reports which fields the print clipped. A locality whose PDFs differ subclasses it: it overrides the
class attributes and hooks below and nothing else (see ``saginaw_twp.py``).
"""
import csv
import hashlib
import json
import re
from dataclasses import dataclass, field
from pathlib import Path

import pdfplumber

from .tables import PdfTable

AUDIT_COLUMNS = ["ID", "Name", "Org Name", "Total Networks Searched", "Time Frame", "License Plate", "Reason",
                 "Case #", "Filters", "Search Time", "Search Type", "Text Prompt", "Moderation"]
EVENT_COLUMNS = ["Timestamp", "User", "Event Type", "Entity Type", "Entity Details", "Event Id"]
SHARED_COLUMNS = ["Organization Name", "Networks Shared With Me", "Networks I'm Sharing"]
UUID = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}")
SEARCH_TIME = re.compile(r"\d\d/\d\d/\d{4}, \d\d:\d\d:\d\d [AP]M UTC")
SEARCH_TYPE = re.compile(r"(search|lookup)( - Mobile)?")
FIRST_LINE_ONLY = re.compile(r"\d\d/\d\d/\d{4},")          # a Time Frame whose second line was clipped
CLIPPED_DETAILS = re.compile(r"^(?:Network|[\w ]+:)$")      # an Entity Details cut off after its first line


@dataclass
class Result:
    kind: str
    rows: list[list[str]]
    columns: list[str]
    problems: list[str] = field(default_factory=list)
    clipped: dict[str, int] = field(default_factory=dict)


class FlockPdf:
    """Read Flock's CSV exports back out of PDFs. Override these in a locality's subclass."""
    locality = ""
    audit_header_separator = ", "    # Flock's audit CSV headers are comma-space separated; the event log's are not

    # Which kind a PDF is, from its Title (the original CSV's name). First match wins.
    title_kinds = (
        ("organization", re.compile(r"Organization Audit", re.I)),
        ("network", re.compile(r"Network[- ]Audit", re.I)),
        ("events", re.compile(r"audit-events", re.I)),
        ("shared", re.compile(r"Shared ?Networks", re.I)),
    )

    # -- hooks ---------------------------------------------------------------------------------------
    def table(self, kind):
        """The ``PdfTable`` that reads this kind. Subclasses return a subclass of it to repair print artefacts."""
        columns, start = {
            "organization": (AUDIT_COLUMNS, UUID), "network": (AUDIT_COLUMNS, UUID),
            "events": (EVENT_COLUMNS, re.compile(r"\d{4}-\d\d-\d\dT")), "shared": (SHARED_COLUMNS, None),
        }[kind]
        return type("Table", (PdfTable,), {"columns": columns, "row_start": start})()

    # -- reading -------------------------------------------------------------------------------------
    def kind_of(self, path):
        """The kind of export a PDF holds, or None for anything else (letters, scanned estimates)."""
        with pdfplumber.open(path) as pdf:
            title = (pdf.metadata or {}).get("Title") or ""
        return next((kind for kind, pattern in self.title_kinds if pattern.search(title)), None)

    def title_of(self, path):
        with pdfplumber.open(path) as pdf:
            return (pdf.metadata or {}).get("Title") or Path(path).stem

    def read(self, path, kind=None):
        kind = kind or self.kind_of(path)
        if kind is None:
            raise ValueError(f"{path}: not a Flock export table")
        table = self.table(kind)
        rows = table.extract(path)
        result = Result(kind, rows, table.columns)
        result.problems = self.validate(result)
        result.clipped = self.clipping(result)
        return result

    def validate(self, result):
        """Problems that mean the extraction is wrong, not merely clipped."""
        problems = []
        rows, columns = result.rows, result.columns
        key = {"organization": "ID", "network": "ID", "events": "Event Id"}.get(result.kind)
        if key:
            ids = [row[columns.index(key)] for row in rows]
            if len(set(ids)) != len(ids):
                problems.append(f"{len(ids) - len(set(ids))} repeated {key} values")
            bad = [i for i in ids if not UUID.fullmatch(i)]
            if bad:
                problems.append(f"{len(bad)} {key} values are not UUIDs")
        if result.kind in ("organization", "network"):
            time_i, type_i, nets_i = (columns.index(c) for c in ("Search Time", "Search Type", "Total Networks Searched"))
            for label, index, test in (("Search Time", time_i, SEARCH_TIME.fullmatch),
                                       ("Search Type", type_i, SEARCH_TYPE.fullmatch),
                                       ("Total Networks Searched", nets_i, str.isdigit)):
                count = sum(not test(row[index]) for row in rows)
                if count:
                    problems.append(f"{count} rows have a malformed {label}")
        if result.kind == "events":
            stamp = columns.index("Timestamp")
            count = sum(not re.fullmatch(r"\d{4}-\d\d-\d\dT[\d:.]+Z", row[stamp]) for row in rows)
            if count:
                problems.append(f"{count} rows have a malformed Timestamp")
        return problems

    def clipping(self, result):
        """Counts of fields whose text the print visibly cut off (information that is not in the PDF)."""
        columns = result.columns
        if result.kind in ("organization", "network"):
            index = columns.index("Time Frame")
            return {"Time Frame (second line missing)": sum(bool(FIRST_LINE_ONLY.fullmatch(r[index])) for r in result.rows)}
        if result.kind == "events":
            index = columns.index("Entity Details")
            return {"Entity Details (cut after first line)": sum(bool(CLIPPED_DETAILS.match(r[index])) for r in result.rows)}
        return {}

    # -- writing -------------------------------------------------------------------------------------
    def write(self, path, columns, rows, *, audit):
        separator = self.audit_header_separator if audit else ","
        with open(path, "w", newline="") as stream:
            stream.write(separator.join(columns) + "\n")
            csv.writer(stream, lineterminator="\n").writerows(rows)

    def extract_folder(self, source, destination):
        """Convert every Flock export PDF in `source` to a CSV in `destination` (never overwriting).

        Audits and shared networks keep the original CSV's name; every administrative event log
        goes into one ``event-logs.csv``, newest first. Each CSV gets a ``.pdflock.json`` beside it
        naming its source PDFs (with hashes), the profile, row counts, problems and clipped fields.
        Returns ({output name: Result}, [skipped PDFs]).
        """
        source, destination = Path(source), Path(destination)
        destination.mkdir(parents=True, exist_ok=True)
        outputs: dict[str, tuple[Result, list[Path]]] = {}
        events: list[Result] = []
        event_sources: list[Path] = []
        skipped = []
        for path in sorted(source.glob("*.pdf")):
            kind = self.kind_of(path)
            if kind is None:
                skipped.append(path)
                continue
            result = self.read(path, kind)
            if kind == "events":
                events.append(result)
                event_sources.append(path)
            else:
                outputs[self.title_of(path)] = (result, [path])
        if events:
            merged = Result("events", sorted((r for e in events for r in e.rows), key=lambda r: r[0], reverse=True),
                            events[0].columns, [p for e in events for p in e.problems],
                            {k: sum(e.clipped.get(k, 0) for e in events) for k in events[0].clipped})
            ids = [r[-1] for r in merged.rows]
            if len(set(ids)) != len(ids):
                merged.problems.append("repeated Event Id across months")
            outputs["event-logs.csv"] = (merged, event_sources)
        for name, (result, paths) in outputs.items():
            target = destination / name
            if target.exists():
                raise FileExistsError(f"{target} exists; pdflock never overwrites")
            self.write(target, result.columns, result.rows, audit=result.kind in ("organization", "network"))
            sidecar = {
                "tool": "pdflock", "locality": self.locality, "kind": result.kind, "rows": len(result.rows),
                "sources": [{"pdf": p.name, "sha256": hashlib.sha256(p.read_bytes()).hexdigest()} for p in paths],
                "problems": result.problems, "clipped_fields": result.clipped,
            }
            (destination / (name + ".pdflock.json")).write_text(json.dumps(sidecar, indent=2) + "\n")
        return {name: result for name, (result, _) in outputs.items()}, skipped
