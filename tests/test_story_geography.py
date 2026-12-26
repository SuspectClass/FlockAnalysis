import pandas as pd
import pytest

from flock.story import classify_agencies

REVIEWED = pd.DataFrame([
    {'department_name': 'Southfield MI PD', 'county': 'Oakland', 'state': 'MI', 'jurisdiction': ''},
    {'department_name': 'Saginaw MI PD', 'county': 'Saginaw', 'state': 'MI', 'jurisdiction': ''},
    {'department_name': 'Michigan State Police', 'county': '', 'state': 'MI', 'jurisdiction': 'statewide'},
])
SEARCHES = pd.DataFrame({
    'org_name': ['Southfield MI PD', 'Saginaw MI PD', 'Michigan State Police', 'Flint MI PD', 'Houston TX PD'],
    'rows': [5, 4, 3, 2, 1],
})


def groups(**options):
    result = classify_agencies(SEARCHES, REVIEWED, **options)
    return dict(zip(result.org_name, zip(result.county_group, result.michigan_jurisdiction_group)))


def test_the_home_county_must_be_named():
    with pytest.raises(TypeError, match='home_county'):
        classify_agencies(SEARCHES, REVIEWED)


def test_the_named_home_county_picks_its_agencies():
    assert groups(home_county='Oakland') == {
        'Southfield MI PD': ('Oakland County: reviewed', 'Oakland County'),
        'Saginaw MI PD': ('Outside Oakland County by assumption', 'Other Michigan agencies'),
        'Michigan State Police': ('Michigan: county not classified', 'State-wide'),
        'Flint MI PD': ('Outside Oakland County by assumption', 'Other Michigan agencies'),
        'Houston TX PD': ('Not applicable', 'Not Michigan'),
    }


def test_one_file_can_list_several_counties_and_the_home_county_picks_one():
    assert groups(home_county='Saginaw') == {
        'Southfield MI PD': ('Outside Saginaw County by assumption', 'Other Michigan agencies'),
        'Saginaw MI PD': ('Saginaw County: reviewed', 'Saginaw County'),
        'Michigan State Police': ('Michigan: county not classified', 'State-wide'),
        'Flint MI PD': ('Outside Saginaw County by assumption', 'Other Michigan agencies'),
        'Houston TX PD': ('Not applicable', 'Not Michigan'),
    }


def test_an_agency_listing_several_counties_is_in_the_home_county_if_any_matches():
    reviewed = pd.concat([REVIEWED, pd.DataFrame([
        {'department_name': 'Fenton MI PD', 'county': 'Genesee; Livingston; Oakland', 'state': 'MI', 'jurisdiction': ''}])])
    searches = pd.concat([SEARCHES, pd.DataFrame({'org_name': ['Fenton MI PD'], 'rows': [6]})])
    for home, expected in [('Oakland', 'Oakland County: reviewed'), ('Genesee', 'Genesee County: reviewed'),
                           ('Saginaw', 'Outside Saginaw County by assumption')]:
        result = classify_agencies(searches, reviewed, home_county=home).set_index('org_name')
        assert result.county_group['Fenton MI PD'] == expected
