"""The agency-county review worksheet: prepare it from a report's agencies, apply the reviewed rows to the agency file."""
import re

import pandas as pd

AGENCY_FILE_COLUMNS = ['department_name', 'county', 'state', 'jurisdiction']
CONTEXT = ['department_name', 'searches', 'label_state_code', 'current_county']
AGENT = ['proposed_county', 'proposed_state', 'proposed_jurisdiction', 'review_confidence', 'review_basis',
         'review_evidence', 'review_scope_note', 'agent_model']
HUMAN = ['human_decision', 'human_county', 'human_state', 'human_jurisdiction', 'human_reviewer', 'human_notes']
WORKSHEET_COLUMNS = CONTEXT + AGENT + HUMAN
DECISIONS = {'pending', 'accepted', 'corrected', 'unresolved'}


def prepare_worksheet(outside_agencies, agency_file, existing=None):
    """One pending row per Michigan label, or label with no resolved state, ordered by search count.

    Labels already in the worksheet keep their rows; only new labels are added.
    """
    wanted = outside_agencies.loc[outside_agencies.state_code.fillna('').isin(['MI', ''])]
    known = agency_file.set_index('department_name').county.to_dict()
    rows = pd.DataFrame({
        'department_name': wanted.org_name,
        'searches': wanted.rows.astype(int),
        'label_state_code': wanted.state_code.fillna(''),
        'current_county': wanted.org_name.map(known).fillna(''),
    })
    for column in WORKSHEET_COLUMNS:
        if column not in rows:
            rows[column] = ''
    rows['human_decision'] = 'pending'
    rows = rows[WORKSHEET_COLUMNS]
    if existing is not None:
        rows = rows.loc[~rows.department_name.isin(existing.department_name)]
        rows = pd.concat([existing, rows], ignore_index=True)
        rows['searches'] = pd.to_numeric(rows.searches)  # a worksheet read back from CSV has text
    return rows.sort_values('searches', ascending=False, kind='stable').reset_index(drop=True)


def reviewed_rows(worksheet):
    """The agency-file rows a worksheet's human decisions accept; raises on a row that cannot be applied."""
    unknown = set(worksheet.human_decision) - DECISIONS
    if unknown:
        raise ValueError(f'Unknown human_decision values: {sorted(unknown)}')
    decided = worksheet.loc[worksheet.human_decision.isin(['accepted', 'corrected'])]
    rows = []
    for row in decided.itertuples(index=False):
        if not row.human_reviewer.strip():
            raise ValueError(f'{row.department_name}: a decision needs a human_reviewer')
        if row.human_decision == 'accepted':
            county, state, jurisdiction = row.proposed_county, row.proposed_state, row.proposed_jurisdiction
        else:
            county, state, jurisdiction = row.human_county, row.human_state, row.human_jurisdiction
        county, state, jurisdiction = county.strip(), state.strip().upper(), jurisdiction.strip().lower()
        if not re.fullmatch(r'[A-Z]{2}', state):
            raise ValueError(f'{row.department_name}: state must be a two-letter code, not {state!r}')
        county = '; '.join(part.strip() for part in county.split(';') if part.strip())
        if any(part.lower().endswith(' county') for part in county.split('; ')):
            raise ValueError(f'{row.department_name}: write the county without "County", not {county!r}')
        if jurisdiction not in ('', 'statewide'):
            raise ValueError(f'{row.department_name}: jurisdiction is blank or "statewide", not {jurisdiction!r}')
        if jurisdiction == 'statewide' and county:
            raise ValueError(f'{row.department_name}: a statewide agency has no county')
        if not county and not jurisdiction:
            raise ValueError(f'{row.department_name}: needs a county or statewide jurisdiction')
        rows.append(dict(department_name=row.department_name, county=county, state=state, jurisdiction=jurisdiction))
    return pd.DataFrame(rows, columns=AGENCY_FILE_COLUMNS)


def apply_worksheet(worksheet, agency_file, outside_agencies=None):
    """The agency file with the reviewed rows added or replaced in place; labels must exist in the data when given."""
    new = reviewed_rows(worksheet)
    if outside_agencies is not None:
        missing = sorted(set(new.department_name) - set(outside_agencies.org_name))
        if missing:
            raise ValueError(f'Labels not in the data: {missing}')
    return _replace_in_place(agency_file, new)


def _replace_in_place(agency_file, new):
    by_name = new.set_index('department_name')
    rows = []
    for row in agency_file.to_dict('records'):
        rows.append({**row, **by_name.loc[row['department_name']].to_dict()} if row['department_name'] in by_name.index else row)
    appended = new.loc[~new.department_name.isin(agency_file.department_name)]
    return pd.concat([pd.DataFrame(rows, columns=AGENCY_FILE_COLUMNS), appended], ignore_index=True)
