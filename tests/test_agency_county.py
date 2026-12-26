import pandas as pd
import pytest

from flock.agency_county import WORKSHEET_COLUMNS, apply_worksheet, prepare_worksheet

AGENCIES = pd.DataFrame([
    {'department_name': 'Southfield MI PD', 'county': 'Oakland', 'state': 'MI', 'jurisdiction': ''},
    {'department_name': 'Michigan State Police', 'county': '', 'state': 'MI', 'jurisdiction': 'statewide'},
])
OUTSIDE = pd.DataFrame({
    'org_name': ['Southfield MI PD', 'Saginaw MI PD', 'MOCIC', 'Houston TX PD'],
    'rows': [5, 4, 3, 9],
    'state_code': ['MI', 'MI', '', 'TX'],
})


def sheet(**changes):
    row = {c: '' for c in WORKSHEET_COLUMNS}
    row.update(department_name='Saginaw MI PD', searches='4', human_decision='pending')
    row.update(changes)
    return pd.DataFrame([row])


def test_the_worksheet_lists_michigan_and_unresolved_labels_by_search_count():
    result = prepare_worksheet(OUTSIDE, AGENCIES)
    assert result.department_name.tolist() == ['Southfield MI PD', 'Saginaw MI PD', 'MOCIC']
    assert result.current_county.tolist() == ['Oakland', '', '']
    assert set(result.human_decision) == {'pending'}
    assert result.columns.tolist() == WORKSHEET_COLUMNS


def test_preparing_again_keeps_existing_rows_and_adds_only_new_labels():
    first = prepare_worksheet(OUTSIDE.iloc[:2], AGENCIES)
    first.loc[first.department_name.eq('Saginaw MI PD'), 'human_decision'] = 'accepted'
    first = first.astype(str)  # as read back from the CSV
    again = prepare_worksheet(OUTSIDE, AGENCIES, existing=first)
    assert again.department_name.tolist() == ['Southfield MI PD', 'Saginaw MI PD', 'MOCIC']
    assert again.set_index('department_name').human_decision.to_dict()['Saginaw MI PD'] == 'accepted'


def test_an_accepted_row_adds_the_agents_values():
    ws = sheet(human_decision='accepted', proposed_county='Saginaw', proposed_state='mi', human_reviewer='SG')
    result = apply_worksheet(ws, AGENCIES, OUTSIDE)
    assert result.iloc[-1].to_dict() == {'department_name': 'Saginaw MI PD', 'county': 'Saginaw', 'state': 'MI', 'jurisdiction': ''}
    assert len(result) == 3


def test_a_corrected_row_replaces_an_existing_row_in_place():
    ws = sheet(department_name='Southfield MI PD', human_decision='corrected', proposed_county='Wayne',
               human_county='Oakland', human_state='MI', human_reviewer='SG')
    result = apply_worksheet(ws, AGENCIES, OUTSIDE)
    assert result.department_name.tolist() == ['Southfield MI PD', 'Michigan State Police']
    assert result.county.tolist() == ['Oakland', '']


def test_pending_and_unresolved_rows_change_nothing():
    for decision in ('pending', 'unresolved'):
        ws = sheet(human_decision=decision, proposed_county='Saginaw', proposed_state='MI', human_reviewer='SG')
        assert apply_worksheet(ws, AGENCIES).to_dict('records') == AGENCIES.to_dict('records')


@pytest.mark.parametrize('changes, message', [
    (dict(human_reviewer=''), 'human_reviewer'),
    (dict(proposed_county='Saginaw County'), 'without "County"'),
    (dict(proposed_state='Michigan'), 'two-letter'),
    (dict(proposed_county='Saginaw', proposed_jurisdiction='regional'), 'statewide'),
    (dict(proposed_county='Saginaw', proposed_jurisdiction='statewide'), 'no county'),
    (dict(proposed_county=''), 'needs a county'),
])
def test_rows_that_cannot_be_applied_are_refused(changes, message):
    values = dict(human_decision='accepted', proposed_county='Saginaw', proposed_state='MI', human_reviewer='SG')
    values.update(changes)
    with pytest.raises(ValueError, match=message):
        apply_worksheet(sheet(**values), AGENCIES)


def test_a_label_not_in_the_data_is_refused():
    ws = sheet(department_name='Saginaw MI Police', human_decision='accepted', proposed_county='Saginaw',
               proposed_state='MI', human_reviewer='SG')
    with pytest.raises(ValueError, match='not in the data'):
        apply_worksheet(ws, AGENCIES, OUTSIDE)


def test_several_counties_are_kept_in_one_cell():
    ws = sheet(department_name='Southfield MI PD', human_decision='corrected', human_county='Genesee;Oakland ; Livingston',
               human_state='MI', human_reviewer='SG')
    assert apply_worksheet(ws, AGENCIES).county.tolist() == ['Genesee; Oakland; Livingston', '']


def test_a_county_in_a_list_must_not_end_in_county():
    ws = sheet(department_name='Southfield MI PD', human_decision='corrected', human_county='Genesee; Oakland County',
               human_state='MI', human_reviewer='SG')
    with pytest.raises(ValueError, match='without "County"'):
        apply_worksheet(ws, AGENCIES)
