import json

import pytest

pytest.importorskip("pdfplumber")
import matplotlib  # noqa: E402

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.backends.backend_pdf import PdfPages  # noqa: E402

from flock.pdflock import LOCALITIES, FlockPdf, SaginawTownship  # noqa: E402

E1, E2, E3 = ("11111111-1111-4111-8111-111111111111", "22222222-2222-4222-8222-222222222222",
              "33333333-3333-4333-8333-333333333333")


def make_pdf(path, title, pages):
    """pages: a list of pages; a page is a list of (x, y, text) in points from the top left of a 792 x 612 sheet."""
    with PdfPages(path, metadata={"Title": title}) as pdf:
        for items in pages:
            fig = plt.figure(figsize=(11, 8.5))
            for x, y, text in items:
                fig.text(x / 792, 1 - y / 612, text, fontsize=7, va="top")
            pdf.savefig(fig)
            plt.close(fig)


EVENT_HEADER = [(50, 40, "Timestamp"), (170, 40, "User"), (260, 40, "Event Type"), (330, 40, "Entity Type"),
                (420, 40, "Entity Details"), (560, 40, "Event Id")]


def event_row(y, stamp, user, kind, entity, details, event_id):
    return [(50, y, stamp), (170, y, user), (260, y, kind), (330, y, entity), (420, y, details), (560, y, event_id)]


def test_event_log_header_only_on_first_page_and_clipped_details(tmp_path):
    make_pdf(tmp_path / "a.pdf", "audit-events_x_2026-08.csv", [
        [*EVENT_HEADER, *event_row(60, "2026-08-02T10:00:00.000Z", "Pat", "create", "networkShare", "Network", E1)],
        [*event_row(40, "2026-08-01T10:00:00.000Z", "Sam", "delete", "customHotlist", "Hotlist Name:", E2)],
    ])
    result = FlockPdf().read(tmp_path / "a.pdf")
    assert result.kind == "events" and result.problems == []
    assert [r[-1] for r in result.rows] == [E1, E2]
    assert result.clipped == {"Entity Details (cut after first line)": 2}


def test_table_split_across_pages_by_column_is_rejoined(tmp_path):
    left = [(50, 40, "ID"), (250, 40, "Name"), (330, 40, "Org Name")]
    middle = [(50, 40, "Total Networks Searched"), (200, 40, "Time Frame"), (300, 40, "License Plate"), (400, 40, "Reason")]
    right = [(50, 40, "Case #"), (150, 40, "Filters"), (250, 40, "Search Time"), (400, 40, "Search Type")]
    make_pdf(tmp_path / "n.pdf", "10_1_2026-10_31_2026-Town PD-Network-Audit.csv", [
        [*left, (50, 60, E1), (250, 60, "***"), (330, 60, "Town PD"), (50, 70, E2), (250, 70, "***"), (330, 70, "Town PD")],
        [*middle, (50, 60, "7"), (200, 60, "10/12/2026,"), (400, 60, "Theft"), (50, 70, "1"), (200, 70, "10/13/2026,"), (400, 70, "Arson")],
        [*right, (50, 60, "***"), (250, 60, "10/14/2026, 02:19:16 PM UTC"), (400, 60, "search"),
         (50, 70, "***"), (250, 70, "10/14/2026, 02:20:00 PM UTC"), (400, 70, "lookup")],
    ])
    result = FlockPdf().read(tmp_path / "n.pdf")
    assert result.problems == []
    row = dict(zip(result.columns, result.rows[1]))
    assert (row["ID"], row["Total Networks Searched"], row["Reason"], row["Search Type"]) == (E2, "1", "Arson", "lookup")
    assert row["Time Frame"] == "10/13/2026," and row["Search Time"] == "10/14/2026, 02:20:00 PM UTC"


def test_kind_comes_from_the_title_and_other_pdfs_are_skipped(tmp_path):
    make_pdf(tmp_path / "letter.pdf", "Microsoft Word - Summary Letter.docx", [[(50, 50, "Dear Mr. Gifford")]])
    make_pdf(tmp_path / "shared.pdf", "Shared Networks.csv", [[(50, 40, "Organization Name"), (250, 40, "Networks Shared With Me"),
                                                            (400, 40, "Networks I'm Sharing"), (50, 60, "Town PD"), (250, 60, "Town PD")]])
    results, skipped = FlockPdf().extract_folder(tmp_path, tmp_path / "out")
    assert list(results) == ["Shared Networks.csv"] and [p.name for p in skipped] == ["letter.pdf"]
    sidecar = json.loads((tmp_path / "out" / "Shared Networks.csv.pdflock.json").read_text())
    assert sidecar["sources"][0]["pdf"] == "shared.pdf" and len(sidecar["sources"][0]["sha256"]) == 64


def test_never_overwrites_existing_output(tmp_path):
    make_pdf(tmp_path / "shared.pdf", "Shared Networks.csv", [[(50, 40, "Organization Name"), (250, 40, "Networks Shared With Me"),
                                                            (400, 40, "Networks I'm Sharing"), (50, 60, "Town PD")]])
    FlockPdf().extract_folder(tmp_path, tmp_path / "out")
    with pytest.raises(FileExistsError):
        FlockPdf().extract_folder(tmp_path, tmp_path / "out")


AUDIT_HEADER = [(30, 40, "ID"), (130, 40, "Name"), (170, 40, "Org Name"), (240, 40, "Total Networks Searched"), (310, 40, "Time Frame"),
                (360, 40, "License Plate"), (410, 40, "Reason"), (470, 40, "Case #"), (520, 40, "Filters"), (600, 40, "Search Time"),
                (660, 40, "Search Type")]


def audit_row(y, search_time, search_type):
    return [(30, y, E1), (130, y, "Pat"), (170, y, "Town PD"), (240, y, "5"), (310, y, "08/31/2026,"), (410, y, "Theft"),
            (470, y, "26-1"), (520, y, "Ford"), (600, y, search_time), (660, y, search_type)]


def test_saginaw_subclass_repairs_overlapping_search_time_and_type(tmp_path):
    # Search Time ran into Search Type's column, so the type's text sits among the time's words.
    row = audit_row(60, "08/31/2026, 07:34:22", "search") + [(700, 60, "AM UTC")]
    make_pdf(tmp_path / "o.pdf", "8_1_2026-8_31_2026-Town PD-Organization Audit.csv", [[*AUDIT_HEADER, *row]])
    base = FlockPdf().read(tmp_path / "o.pdf")
    fixed = SaginawTownship().read(tmp_path / "o.pdf")
    assert fixed.problems == [] and base.problems, "the base class reports the overlap; the subclass repairs it"
    values = dict(zip(fixed.columns, fixed.rows[0]))
    assert (values["Search Time"], values["Search Type"]) == ("08/31/2026, 07:34:22 AM UTC", "search")


def test_localities_are_registered():
    assert LOCALITIES["saginaw-twp"] is SaginawTownship
