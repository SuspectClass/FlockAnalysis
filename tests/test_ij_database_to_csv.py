import csv
import sys
from datetime import date
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import ij_database_to_csv as ij  # noqa: E402

PAGE = '''<span data-alpr-count>2</span>
<button data-alpr-pin="1" data-lat="39.5" data-lng="-84.4"></button>
<article data-alpr-incident="1" data-title="Sharonville, OH &#8211; December 2024" data-location="Sharonville"
 data-state-name="Ohio" data-date="2026-12-01" data-type-name="Stalking" data-manufacturer-name="Flock">
<dl><dt>Date</dt><dd>December 2026</dd></dl>
<div class="alpr-incident-tracker__description"><p>Searched <b>29</b> times.</p></div>
<a class="alpr-incident-tracker__source" href="https://example.com/a">a</a>
<a class="alpr-incident-tracker__source" href="https://example.com/b">b</a></article>
<article data-alpr-incident="2" data-title="Akron, OH &#8211; May 2026" data-location="Akron" data-state-name="Ohio"
 data-date="2026-05-01" data-type-name="Other Misuse" data-manufacturer-name="Flock">
<dl><dt>Date</dt><dd>May 2026</dd></dl>
<div class="alpr-incident-tracker__description">Tracked an activist.</div>
<a class="alpr-incident-tracker__source" href="https://example.com/c">c</a></article>
<article class="other">not an incident</article>'''


def test_parse_reads_incidents_pins_and_flags():
    rows = ij.parse(PAGE, today=date(2026, 11, 1))
    assert [r['incident_id'] for r in rows] == ['1', '2']
    first = rows[0]
    assert first['summary'] == 'Searched 29 times.'
    assert first['original_source_url'] == 'https://example.com/a | https://example.com/b'
    assert (first['latitude'], first['longitude']) == ('39.5', '-84.4')
    assert first['quality_flags'] == 'title_date_differs_from_display_date; date_after_extraction_month'
    assert rows[1]['quality_flags'] == '' and rows[1]['latitude'] == ''


def test_parse_rejects_count_mismatch_duplicates_and_empty():
    with pytest.raises(ValueError, match='page says 3'):
        ij.parse(PAGE.replace('data-alpr-count>2', 'data-alpr-count>3'))
    with pytest.raises(ValueError, match='duplicate'):
        ij.parse(PAGE.replace('data-alpr-incident="2"', 'data-alpr-incident="1"').replace('count>2', 'count>2'))
    with pytest.raises(ValueError, match='no incidents'):
        ij.parse('<html></html>')


def test_main_writes_csv(tmp_path):
    src, out = tmp_path / 'page.html', tmp_path / 'out.csv'
    src.write_text(PAGE, encoding='utf-8')
    ij.main(['--html', str(src), '--out', str(out)])
    with out.open(encoding='utf-8-sig', newline='') as f:
        rows = list(csv.DictReader(f))
    assert len(rows) == 2 and list(rows[0]) == ij.FIELDS
