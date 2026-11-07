"""Explicit source manifest; split copies are deliberately excluded."""
from pathlib import Path
CODE_DIR = Path(__file__).resolve().parents[1]
BASE_DIR = CODE_DIR.parent
DATA_DIR = BASE_DIR / 'data' / 'novi'
FOIA_RECORDS_DIR = DATA_DIR / 'foia'
FOIA_RECORD_FILES = tuple(sorted(FOIA_RECORDS_DIR.glob('N*.md')))
SUPPLEMENTAL_AGENCY_DATA = BASE_DIR / 'data' / 'supplemental_agency_data.csv'
DERIVED_DATA_DIR = BASE_DIR / 'data' / 'derived'
EXPORTS_DIR = BASE_DIR / 'exports' / 'novi-analysis'
TIMEZONE = 'America/Detroit'
NOVI = 'Novi MI PD'
NOVI_NETWORK_NAME = 'Novi MI PD'
SHARING_SNAPSHOT_DATE = '2026-10-05'
DATASET_FILES = {
    'organization_audit': DATA_DIR / 'Flock Organization Audit Log8_1_2026-8_29_2026-Novi MI PD-Audit.csv',
    'network_august': DATA_DIR / 'Network Audit Log8_1_2026-8_31_2026-Novi MI PD-Network-Audit.csv',
    # The local basename starts with "Flock Organization"; the corrected FOIA record identifies it as a Network Audit Log.
    'network_september': DATA_DIR / 'Flock Organization Audit Log8_31_2026-9_29_2026-Novi MI PD-Network-Audit.csv',
    'shared_networks': DATA_DIR / 'SharedNetworks_2026_October_5.csv',
    'event_logs': DATA_DIR / 'event-logs.csv',
}
# Drive IDs from the current FOIA records. The August network CSV combines
# the Aug 1–15 and Aug 16–31 exports; September uses the combined Aug 31–Sep 29 file.
SOURCE_IDS = {
    'organization_audit': ('1xHnYLQe2HQzjgroxMRu9BvzLTqOybdkouO7HIiMbg',),
    'network_august': (
        '1EpCWAwq2AybYJ5r88H38jEVC0NIaej15Mh-j8gITJmo',
        '1wL9Au51w9852U0bcnoT_Qd8PI0TqYrkayRuHpkJqbQk',
    ),
    'network_september': ('1qpRp8JKHUFpmTfw9-ZV96RvHR4NrhOe_',),
    'shared_networks': ('1tNPgyWBY6kx5T_H_7sv1Ngl52Cj49NScBzvrMOnhQek',),
    'event_logs': ('1FiXdf3encnY5GM0K1uk7y0wOLHqFYMf0qFW9CQUJUBI',),
}
AUDITS = ('organization_audit', 'network_august', 'network_september')


def validate_required_files(files=DATASET_FILES):
    missing = [str(path) for path in files.values() if not Path(path).is_file()]
    if missing:
        raise FileNotFoundError('Missing source files; place them in data/novi or update flock/config.py:\n' + '\n'.join(missing))
