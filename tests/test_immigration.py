import duckdb
import pandas as pd

from flock.immigration import sql_condition, tag_reason, tag_rows

LABELS = ['Immigration (civil/administrative)', 'Immigration (criminal)']
TERMS = {
    'ICE': ('1', r'(?-i:\bICE\b)'),
    'ice (not uppercase)': ('2', r'(?-i:\b(?:Ice|ice)\b)'),
    'immigration': ('1', r'\bimmigra\w*'),
    '287(g)': ('1', r'\b287\s*[./(\-]?\s*\(?g\)?'),
    'HSI': ('2', r'\bHSI\b'),
}


def test_category_only_does_not_count_as_keyword():
    assert tag_reason('Immigration (criminal) - investigation', TERMS, LABELS) == (
        'Immigration (criminal)', '', '', 'category')


def test_multiple_categories_and_keyword():
    stated, names, tier, basis = tag_reason(
        'Child Abuse/Neglect, Immigration (civil/administrative) - Fraud / ICE', TERMS, LABELS)
    assert (stated, names, tier, basis) == ('Immigration (civil/administrative)', 'ICE', '1', 'category+keyword')


def test_keyword_only_tier_is_best_tier():
    assert tag_reason('Drugs/Narcotics - assist hsi and ICE', TERMS, LABELS)[2:] == ('1', 'keyword')


def test_ice_case_split():
    assert tag_reason('Other - ICE', TERMS, LABELS)[1:3] == ('ICE', '1')
    assert tag_reason('Other - ice', TERMS, LABELS)[1:3] == ('ice (not uppercase)', '2')


def test_word_boundaries_avoid_substrings():
    assert tag_reason('Theft - police office service notice', TERMS, LABELS)[3] == ''


def test_287g_variants():
    for text in ['287g', '287(g)', '287 (g)', '287/g', '287.g']:
        assert tag_reason(f'Other - {text}', TERMS, LABELS)[1] == '287(g)', text


def test_blank_reason():
    assert tag_reason(None, TERMS, LABELS) == ('', '', '', '')


def test_tag_rows_filters_and_sql_prefilter_is_superset():
    frame = pd.DataFrame({'reason': ['Theft', 'Other - ICE hold', 'Immigration (criminal)', 'Drugs - HSI', 'Hero ice cream']})
    con = duckdb.connect()
    con.register('f', frame)
    sql_hits = set(con.sql(f"SELECT reason FROM f WHERE {sql_condition('reason', TERMS, LABELS)}").df().reason)
    tagged = tag_rows(frame, TERMS, LABELS)
    assert set(tagged.reason) <= sql_hits
    assert list(tagged.reason) == ['Other - ICE hold', 'Immigration (criminal)', 'Drugs - HSI', 'Hero ice cream']


def test_log_subset_round_trips_in_source_layout(tmp_path):
    from flock.immigration import read_log_header, write_log_subset
    source = tmp_path / 'log.csv'
    raw = ('ID, Name, Org Name, Time Frame, Case #\r\n'
           'a1,Bob,"X, PD","07/29/2026, 05:30 PM UTC\n08/28/2026, 05:30 PM UTC",\r\n'
           'b2,***,Y PD,"t1\nt2",WB 1\r\n')
    source.write_bytes(raw.encode())
    header, columns = read_log_header(source)
    assert columns == ['id', 'name', 'org_name', 'time_frame', 'case']
    frame = pd.DataFrame([
        ['a1', 'Bob', 'X, PD', '07/29/2026, 05:30 PM UTC\n08/28/2026, 05:30 PM UTC', None],
        ['b2', '***', 'Y PD', 't1\nt2', 'WB 1'],
    ], columns=columns)
    out = tmp_path / 'out.csv'
    write_log_subset(frame, header, columns, out)
    assert out.read_bytes() == raw.encode()
