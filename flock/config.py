"""Explicit source manifest; split copies are deliberately excluded."""
from pathlib import Path
CODE_DIR = Path(__file__).resolve().parents[1]
BASE_DIR = CODE_DIR.parent
DATA_DIR = BASE_DIR / 'data' / 'novi'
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
    'network_september': DATA_DIR / 'Flock Organization Audit Log8_31_2026-9_29_2026-Novi MI PD-Network-Audit.csv',
    'shared_networks': DATA_DIR / 'SharedNetworks_2026_October_5.csv',
    'event_logs': DATA_DIR / 'event-logs.csv',
}
SOURCE_IDS = dict(zip(DATASET_FILES, [
    '1S0sO19cjB4NCdCnkYeg0FJqPcMQpmW7h', '1N_pU3CXXJm2xoOg-7TkKd1F1jY4xhWE9',
    '1qpRp8JKHUFpmTfw9-ZV96RvHR4NrhOe_', '1HyvNwUPyYWiHzFNmqNJGzyCfCpAF6u11',
    '1DfX1ccSAVFmC3YP-SotIuhO6XfVgNPXg']))
AUDITS = ('organization_audit', 'network_august', 'network_september')


def validate_required_files(files=DATASET_FILES):
    missing = [str(path) for path in files.values() if not Path(path).is_file()]
    if missing:
        raise FileNotFoundError('Missing source files; place them in data/novi or update flock/config.py:\n' + '\n'.join(missing))
