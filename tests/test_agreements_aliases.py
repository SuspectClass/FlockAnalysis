import pandas as pd
import pytest

from flock.agency_names import identity
from flock.agreements import ALIASES_COLUMNS, crosswalk, load_aliases

ROSTER = pd.DataFrame([
    {'LAW ENFORCEMENT AGENCY': 'Missouri Highway Patrol', 'STATE': 'Missouri', 'SUPPORT TYPE': 'Task Force',
     'signed_date': pd.Timestamp('2026-01-02'), 'source_record': 2},
])
ROSTER[['state_code', 'agency_key']] = pd.DataFrame(
    [identity(n, s) for n, s in zip(ROSTER['LAW ENFORCEMENT AGENCY'], ROSTER.STATE)])
ALIAS = {'Missouri State Highway Patrol': ('MO', 'Missouri Highway Patrol')}


def aliases_file(folder, *rows, columns=ALIASES_COLUMNS):
    path = folder / 'aliases.csv'
    pd.DataFrame(rows, columns=columns).to_csv(path, index=False)
    return path


def test_an_alias_matches_a_differently_spelled_label_and_says_so():
    result = crosswalk(['Missouri State Highway Patrol'], ROSTER, ALIAS).iloc[0]
    assert result.match_status == 'Matched reviewed alias'
    assert result.roster_agency_names == 'Missouri Highway Patrol'


def test_a_label_without_an_alias_stays_unmatched():
    result = crosswalk(['MO - Missouri State Highway Patrol'], ROSTER, {}).iloc[0]
    assert result.match_status == 'Unmatched'


def test_an_alias_for_an_agency_not_on_the_roster_fails():
    with pytest.raises(ValueError, match="not on the roster"):
        crosswalk([], ROSTER, {'Other': ('MO', 'Missouri Water Patrol')})


def test_the_aliases_file_is_read_as_label_to_state_and_roster_name(tmp_path):
    path = aliases_file(tmp_path, ('Missouri State Highway Patrol ', 'MO', 'Missouri Highway Patrol', 'a@example.org', '2026-10-28T01:54:26Z', 'spelling'))
    assert load_aliases(path) == ALIAS


def test_a_header_only_aliases_file_lists_none(tmp_path):
    assert load_aliases(aliases_file(tmp_path)) == {}


def test_a_missing_aliases_file_says_what_it_is_for(tmp_path):
    with pytest.raises(ValueError, match="is missing: it lists the reviewed Flock labels"):
        load_aliases(tmp_path / 'aliases.csv')


@pytest.mark.parametrize('row, message', [
    (('A', 'MO', '', 'r', '2026-10-28', 'note'), 'every field needs a value'),
    (('A', 'XX', 'B', 'r', '2026-10-28', 'note'), "'XX' is not a state code"),
    (('A', 'MO', 'B', 'r', 'last week', 'note'), "reviewed_at 'last week' is not a date or time"),
])
def test_a_bad_row_names_its_line(tmp_path, row, message):
    with pytest.raises(ValueError, match=message):
        load_aliases(aliases_file(tmp_path, row))


def test_a_label_listed_twice_or_the_wrong_columns_fail(tmp_path):
    row = ('A', 'MO', 'B', 'r', '2026-10-28', 'note')
    with pytest.raises(ValueError, match="more than once"):
        load_aliases(aliases_file(tmp_path, row, row))
    with pytest.raises(ValueError, match="must have the columns"):
        load_aliases(aliases_file(tmp_path, ('A', 'MO'), columns=['org_name', 'state_code']))
