import pandas as pd

from flock.misuse import incident_type_label, incident_type_labels


def test_the_reviewed_type_wins_then_the_original_then_not_specified():
    reviewed = pd.Series(['Stalking', None, None, '', 'Error', 'Other Misuse'])
    original = pd.Series(['Misidentification', 'Non Law-Enforcement Use', None, None, None, None])
    assert incident_type_labels(reviewed, original).tolist() == [
        'Stalking', 'Non Law-Enforcement Use', 'Other / Not Specified', 'Other / Not Specified',
        'Misidentification', 'Other / Not Specified',
    ]


def test_one_type_is_relabeled_or_left_alone():
    assert incident_type_label('Error') == 'Misidentification'
    assert incident_type_label('Not specified') == 'Other / Not Specified'
    assert incident_type_label('Stalking') == 'Stalking'
    assert incident_type_label('') == ''
