#!/usr/bin/env python3
"""Turn a saved copy of the IJ Database of ALPR Abuse page into a CSV.

IJ publishes no CSV or API, and fetching the page by script is refused (HTTP 403).
The procedure is: open https://ij.org/the-ij-database-of-alpr-abuse/ in a browser,
save the page as HTML, then run (from code/):

    python scripts/ij_database_to_csv.py --html "~/Downloads/saved page.html" \\
        --out ../data/ij_alpr_abuse_all_YYYY_MM_DD.csv

The incidents are in the page as <article data-alpr-incident=...> elements, with
map pins as <button data-alpr-pin=...>. Parsing logic recovered from the original
Codex extraction (Oct 27, 2026).
"""
import argparse
import csv
import re
from datetime import date
from html import unescape
from html.parser import HTMLParser
from pathlib import Path

URL = "https://ij.org/the-ij-database-of-alpr-abuse/"
FIELDS = [
    "incident_id", "source_title", "location", "state", "date_display", "date_raw",
    "incident_type", "camera_vendor", "summary", "original_source_url",
    "latitude", "longitude", "quality_flags", "database_url",
]


class _Text(HTMLParser):
    """Collect text and the first tag's attributes from an HTML fragment."""

    def __init__(self):
        super().__init__()
        self.parts, self.attrs = [], {}

    def handle_starttag(self, tag, attrs):
        if not self.attrs:
            self.attrs = dict(attrs)

    def handle_data(self, data):
        self.parts.append(data)


def _plain(fragment):
    p = _Text()
    p.feed(fragment)
    return " ".join(unescape(" ".join(p.parts)).split())


def _attrs(tag):
    p = _Text()
    p.feed(tag)
    return p.attrs


def parse(html, today=None):
    today = today or date.today()
    this_month = today.strftime("%Y-%m")
    pins = {}
    for m in re.finditer(r"<button\b[^>]*data-alpr-pin=[^>]*>", html):
        a = _attrs(m.group())
        pins[a["data-alpr-pin"]] = a
    rows = []
    for m in re.finditer(r"<article\b([^>]*data-alpr-incident=[^>]*)>(.*?)</article>", html, re.S):
        a = _attrs("<article" + m[1] + ">")
        body = m[2]
        display = {
            _plain(k): _plain(v)
            for k, v in re.findall(r"<dt[^>]*>(.*?)</dt>\s*<dd[^>]*>(.*?)</dd>", body, re.S)
        }
        desc = re.search(r'<div class="alpr-incident-tracker__description">(.*?)</div>', body, re.S)
        links = [
            _attrs(t.group()).get("href", "")
            for t in re.finditer(r'<a\b[^>]*class="alpr-incident-tracker__source"[^>]*>', body)
        ]
        title = unescape(a.get("data-title", ""))
        raw_date = a.get("data-date", "")
        flags = []
        title_date = re.search(r"([A-Z][a-z]+ \d{4})$", title)
        if title_date and title_date[1] != display.get("Date", ""):
            flags.append("title_date_differs_from_display_date")
        if raw_date and raw_date[:7] > this_month:
            flags.append("date_after_extraction_month")
        pin = pins.get(a["data-alpr-incident"], {})
        rows.append({
            "incident_id": a["data-alpr-incident"],
            "source_title": title,
            "location": a.get("data-location", ""),
            "state": a.get("data-state-name", ""),
            "date_display": display.get("Date", ""),
            "date_raw": raw_date,
            "incident_type": a.get("data-type-name", ""),
            "camera_vendor": a.get("data-manufacturer-name", ""),
            "summary": _plain(desc[1]) if desc else "",
            "original_source_url": " | ".join(links),
            "latitude": pin.get("data-lat", ""),
            "longitude": pin.get("data-lng", ""),
            "quality_flags": "; ".join(flags),
            "database_url": URL,
        })
    count = re.search(r"data-alpr-count>(\d+)", html)
    if count and len(rows) != int(count[1]):
        raise ValueError(f"parsed {len(rows)} incidents but the page says {count[1]}")
    if len({r["incident_id"] for r in rows}) != len(rows):
        raise ValueError("duplicate incident_id values")
    if not rows:
        raise ValueError("no incidents found; the page markup may have changed")
    return rows


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--html", type=Path, required=True, help="the saved IJ database page (HTML)")
    ap.add_argument("--out", type=Path, required=True, help="CSV path to write")
    args = ap.parse_args(argv)

    html = args.html.expanduser().read_text(encoding="utf-8")
    rows = parse(html)
    with args.out.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        w.writerows(rows)
    flagged = sum(bool(r["quality_flags"]) for r in rows)
    print(f"wrote {len(rows)} incidents ({flagged} with quality flags) to {args.out}")


if __name__ == "__main__":
    main()
